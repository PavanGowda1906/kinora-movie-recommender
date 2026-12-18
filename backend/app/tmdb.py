"""TMDB poster/overview enrichment with an on-disk cache.

Works with no key at all (returns nothing; the frontend draws placeholder
posters). Set ``TMDB_API_KEY`` (v3 key) or ``TMDB_READ_TOKEN`` (v4 bearer) and
missing titles are fetched in the background as they are browsed. Use
``python -m scripts.fetch_tmdb`` to prefetch the whole catalogue.
"""
from __future__ import annotations

import json
import re
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "tmdb_cache.json"
IMG = "https://image.tmdb.org/t/p"
API = "https://api.themoviedb.org/3"

_lock = threading.Lock()
_cache: dict[str, dict] = {}
_inflight: set[str] = set()
_pool = ThreadPoolExecutor(max_workers=8)
_dirty = 0


def _load() -> None:
    global _cache
    if CACHE_PATH.exists():
        try:
            _cache = json.loads(CACHE_PATH.read_text())
        except json.JSONDecodeError:
            _cache = {}


_load()


def enabled() -> bool:
    return bool(os.getenv("TMDB_API_KEY") or os.getenv("TMDB_READ_TOKEN"))


def _key(tmdb_id) -> str | None:
    """Cache key: "123" for a movie, "tv123" for a series (TMDB's TV ids are a separate namespace)."""
    if isinstance(tmdb_id, str) and tmdb_id.startswith("tv"):
        return f"tv{int(tmdb_id[2:])}" if tmdb_id[2:].isdigit() else None
    try:
        return str(int(tmdb_id))
    except (TypeError, ValueError):
        return None


def _path(k: str) -> str:
    return f"/tv/{k[2:]}" if k.startswith("tv") else f"/movie/{k}"


def lookup(tmdb_id) -> dict:
    k = _key(tmdb_id)
    raw = _cache.get(k) if k else None
    if not raw:
        return {}
    return {
        "poster": f"{IMG}/w500{raw['poster_path']}" if raw.get("poster_path") else None,
        "backdrop": f"{IMG}/w1280{raw['backdrop_path']}" if raw.get("backdrop_path") else None,
        "overview": raw.get("overview") or None,
        "runtime": raw.get("runtime") or None,
        "tagline": raw.get("tagline") or None,
    }


def fetch_one(tmdb_id: str, session: requests.Session | None = None) -> dict | None:
    s = session or requests
    params, headers = {}, {}
    if os.getenv("TMDB_READ_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['TMDB_READ_TOKEN']}"
    else:
        params["api_key"] = os.environ["TMDB_API_KEY"]
    try:
        r = s.get(f"{API}{_path(_key(tmdb_id))}", params=params, headers=headers, timeout=6)
    except requests.RequestException:
        return None
    if r.status_code == 404:
        return {"missing": True}
    if not r.ok:
        return None
    j = r.json()
    if j.get("runtime") is None and j.get("episode_run_time"):
        j["runtime"] = j["episode_run_time"][0]
    return {k: j.get(k) for k in ("poster_path", "backdrop_path", "overview", "runtime", "tagline")}


def _store(k: str, val: dict | None) -> None:
    global _dirty
    with _lock:
        _inflight.discard(k)
        if val is None:
            return
        _cache[k] = val
        _dirty += 1
        if _dirty >= 20:
            save()


def save() -> None:
    global _dirty
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(_cache))
    tmp.replace(CACHE_PATH)
    _dirty = 0


def ensure(ids, block: bool = False) -> None:
    """Fetch any uncached ids. Non-blocking by default (results appear on next request)."""
    if not enabled():
        return
    todo = []
    with _lock:
        for t in ids:
            k = _key(t)
            if k and k not in _cache and k not in _inflight:
                _inflight.add(k)
                todo.append(k)
    futures = [_pool.submit(lambda k=k: _store(k, fetch_one(k))) for k in todo]
    if block:
        for f in futures:
            f.result(timeout=8)
        with _lock:
            if _dirty:
                save()


# --- Film-page extras: cast, crew, trailer, where to watch -------------------
# Kept in their own cache so the prefetched poster cache stays untouched. Fetched
# on demand when a film page is opened and refreshed after a week (streaming
# availability changes).

EXTRAS_PATH = CACHE_PATH.with_name("tmdb_extras.json")
EXTRAS_TTL = 7 * 24 * 3600
EXTRAS_VERSION = 3  # bump when the stored shape changes
REGION = os.getenv("WATCH_REGION", "IN")
_extras: dict[str, dict] = {}
_extras_lock = threading.Lock()

if EXTRAS_PATH.exists():
    try:
        _extras = json.loads(EXTRAS_PATH.read_text())
    except json.JSONDecodeError:
        _extras = {}

_CREW_JOBS = ("Director", "Screenplay", "Writer", "Story", "Original Music Composer", "Director of Photography", "Producer")


def _img(path: str | None, size: str) -> str | None:
    return f"{IMG}/{size}{path}" if path else None


def _shape_extras(j: dict) -> dict:
    credits = j.get("credits") or {}
    cast = [{"id": c.get("id"), "name": c["name"], "character": c.get("character") or None, "photo": _img(c.get("profile_path"), "w185")}
            for c in sorted(credits.get("cast", []), key=lambda c: c.get("order", 99))[:16]]
    crew, seen = [], set()
    for c in (j.get("created_by") or [])[:2]:     # series
        seen.add(c["name"])
        crew.append({"id": c.get("id"), "name": c["name"], "job": "Creator"})
    for job in _CREW_JOBS:
        for c in [c for c in credits.get("crew", []) if c.get("job") == job][:2]:
            if c["name"] not in seen and len(crew) < 6:
                seen.add(c["name"])
                crew.append({"id": c.get("id"), "name": c["name"], "job": "Music" if job == "Original Music Composer" else
                             "Cinematography" if job == "Director of Photography" else job})
    vids = [v for v in (j.get("videos") or {}).get("results", []) if v.get("site") == "YouTube" and v.get("key")]
    rank = {"Trailer": 0, "Teaser": 1, "Clip": 2, "Featurette": 3}
    lang = j.get("original_language")
    vids.sort(key=lambda v: (rank.get(v.get("type"), 9), v.get("iso_639_1") != lang, not v.get("official"),
                             v.get("published_at") or ""))
    trailer = {"key": vids[0]["key"], "name": vids[0].get("name"), "type": vids[0].get("type")} if vids else None
    region = ((j.get("watch/providers") or {}).get("results") or {}).get(REGION) or {}

    def provs(kind):
        return [{"name": p["provider_name"], "logo": _img(p.get("logo_path"), "w92")}
                for p in sorted(region.get(kind, []), key=lambda p: p.get("display_priority", 99))][:8]

    stream = provs("flatrate") + provs("free") + provs("ads")
    names = {p["name"] for p in stream}
    stream = [p for p in stream if not (p["name"].endswith(" with Ads") and p["name"][:-9] in names)]
    providers = {"link": region.get("link"), "stream": stream,
                 "rent": provs("rent"), "buy": provs("buy"), "region": REGION}
    return {"cast": cast, "crew": crew, "trailer": trailer, "providers": providers}


def extras(tmdb_id) -> dict | None:
    """Cast, key crew, best YouTube trailer and regional streaming providers, or None if unavailable."""
    k = _key(tmdb_id)
    if not k:
        return None
    return _cached_fetch(k, _path(k), {"append_to_response": "credits,videos,watch/providers",
                                            "include_video_language": "en,hi,kn,te,ta,ml,ja,ko,fr,es,null"},
                         _shape_extras)


def _cached_fetch(key: str, path: str, params: dict, shape) -> dict | None:
    """GET a TMDB resource through the extras cache; serve a stale copy if TMDB is unreachable."""
    now = time.time()
    hit = _extras.get(key)
    if hit and hit.get("v") != EXTRAS_VERSION:
        hit = None
    if hit and now - hit.get("at", 0) < EXTRAS_TTL:
        return hit["data"]
    if not enabled():
        return hit["data"] if hit else None
    params, headers = dict(params), {}
    if os.getenv("TMDB_READ_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['TMDB_READ_TOKEN']}"
    else:
        params["api_key"] = os.environ["TMDB_API_KEY"]
    try:
        r = requests.get(f"{API}{path}", params=params, headers=headers, timeout=6)
    except requests.RequestException:
        return hit["data"] if hit else None
    if r.status_code == 404:
        return None
    if not r.ok:
        return hit["data"] if hit else None
    data = shape(r.json())
    with _extras_lock:
        _extras[key] = {"at": now, "v": EXTRAS_VERSION, "data": data}
        tmp = EXTRAS_PATH.with_suffix(".extras.tmp")
        tmp.write_text(json.dumps(_extras))
        tmp.replace(EXTRAS_PATH)
    return data


def _shape_person(j: dict) -> dict:
    credits: dict[tuple, dict] = {}
    for kind, block in (("movie", j.get("movie_credits") or {}), ("tv", j.get("tv_credits") or {})):
        for c in block.get("cast", []):
            credits.setdefault((kind, c["id"]), {"tmdb_id": c["id"], "kind": kind, "roles": []})["roles"].append(
                c.get("character") or "Actor")
        for c in block.get("crew", []):
            job = {"Original Music Composer": "Music", "Director of Photography": "Cinematography"}.get(c.get("job"), c.get("job"))
            credits.setdefault((kind, c["id"]), {"tmdb_id": c["id"], "kind": kind, "roles": []})["roles"].append(job)
    return {
        "id": j.get("id"), "name": j.get("name"), "photo": _img(j.get("profile_path"), "h632"),
        "bio": re.sub(r"\*\*|__", "", (j.get("biography") or "")).strip() or None, "known_for": j.get("known_for_department"),
        "born": j.get("birthday"), "died": j.get("deathday"), "place": j.get("place_of_birth"),
        "credits": list(credits.values()), "total": len(credits),
    }


def person(person_id: int) -> dict | None:
    """A cast or crew member's profile and full film credits (TMDB ids)."""
    return _cached_fetch(f"p{int(person_id)}", f"/person/{int(person_id)}", {"append_to_response": "movie_credits,tv_credits"},
                         _shape_person)


_people_search: dict[str, tuple[float, list]] = {}


def search_people(q: str, limit: int = 10) -> list[dict]:
    """Live TMDB people search (actors and film-makers), memoised for an hour per query."""
    q = " ".join(q.lower().split())
    if len(q) < 3 or not enabled():
        return []
    hit = _people_search.get(q)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    params, headers = {"query": q, "include_adult": "false"}, {}
    if os.getenv("TMDB_READ_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['TMDB_READ_TOKEN']}"
    else:
        params["api_key"] = os.environ["TMDB_API_KEY"]
    try:
        r = requests.get(f"{API}/search/person", params=params, headers=headers, timeout=4)
        rows = r.json().get("results", []) if r.ok else None
    except (requests.RequestException, ValueError):
        rows = None
    if rows is None:
        return hit[1] if hit else []
    out = [{"id": p["id"], "name": p["name"], "photo": _img(p.get("profile_path"), "w185"),
            "known_for": p.get("known_for_department"),
            "titles": [k.get("title") or k.get("name") for k in p.get("known_for", [])][:2]}
           for p in rows if p.get("profile_path") and p.get("popularity", 0) >= 1][:limit]
    if len(_people_search) > 500:
        _people_search.clear()
    _people_search[q] = (time.time(), out)
    return out
