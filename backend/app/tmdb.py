"""TMDB poster/overview enrichment with an on-disk cache.

Works with no key at all (returns nothing; the frontend draws placeholder
posters). Set ``TMDB_API_KEY`` (v3 key) or ``TMDB_READ_TOKEN`` (v4 bearer) and
missing titles are fetched in the background as they are browsed. Use
``python -m scripts.fetch_tmdb`` to prefetch the whole catalogue.
"""
from __future__ import annotations

import json
import os
import threading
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
    try:
        return str(int(tmdb_id))
    except (TypeError, ValueError):
        return None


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
        r = s.get(f"{API}/movie/{tmdb_id}", params=params, headers=headers, timeout=6)
    except requests.RequestException:
        return None
    if r.status_code == 404:
        return {"missing": True}
    if not r.ok:
        return None
    j = r.json()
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
