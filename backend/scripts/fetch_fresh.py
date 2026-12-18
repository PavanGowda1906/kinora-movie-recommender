"""Snapshot recent and Indian-language films from TMDB into catalog/fresh.json.

MovieLens (the training data) stops in 2018 and is almost entirely Hollywood.
This adds a second layer to the catalogue: Hindi, Kannada, Telugu, Tamil and
Malayalam films plus recent global releases, with TMDB keywords so the
content-based model can place them. They have no MovieLens ratings, so they
enter the hybrid as cold-start items (see README).

    python -m scripts.fetch_fresh && python -m scripts.train

The snapshot is committed, so a fresh clone works without a TMDB key.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import tmdb  # noqa: E402
from recsys.data import FRESH_PATH, LIVE_FRESH_PATH, ML_END, load_fresh  # noqa: E402

INDIAN = ("hi", "kn", "te", "ta", "ml")
# World cinema and more Indian languages: the best-known films plus what's popular lately
WORLD = ("ko", "ja", "es", "fr", "zh", "it", "de", "pt", "tr", "th", "ru", "mr", "bn", "pa")
S = requests.Session()


def get(path: str, **params) -> dict:
    headers = {}
    if tmdb.os.getenv("TMDB_READ_TOKEN"):
        headers["Authorization"] = f"Bearer {tmdb.os.environ['TMDB_READ_TOKEN']}"
    else:
        params["api_key"] = tmdb.os.environ["TMDB_API_KEY"]
    for attempt in range(6):
        try:
            r = S.get(f"{tmdb.API}{path}", params=params, headers=headers, timeout=10)
        except requests.RequestException:
            time.sleep(1 + attempt)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(float(r.headers.get("Retry-After", 1 + attempt)))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"TMDB kept failing for {path}")


def pages(path: str, n: int, **params) -> list[dict]:
    out = []
    for p in range(1, n + 1):
        j = get(path, page=p, **params)
        out += j.get("results", [])
        if p >= j.get("total_pages", 1):
            break
    return out


def main(out_path: Path = FRESH_PATH):
    if not tmdb.enabled():
        sys.exit("Set TMDB_API_KEY or TMDB_READ_TOKEN in backend/.env first.")
    today = date.today()
    movies: dict[int, dict] = {}
    lists: dict[str, list[int]] = {}

    def add(rows, key=None):
        ids = []
        for m in rows:
            if m.get("adult") or not m.get("release_date") or not m.get("poster_path"):
                continue
            movies.setdefault(m["id"], m)
            ids.append(m["id"])
        if key:
            lists[key] = list(dict.fromkeys(lists.get(key, []) + ids))
        return ids

    disc = "/discover/movie"
    print("Fetching lists…")
    add(pages("/trending/movie/week", 5), "trending")
    add(pages("/movie/now_playing", 4, region="IN"), "now_playing")
    add(pages(disc, 15, sort_by="popularity.desc", **{"primary_release_date.gte": ML_END,
        "primary_release_date.lte": today.isoformat(), "vote_count.gte": 150}), "recent")
    for lang in INDIAN:
        common = {"with_original_language": lang, "primary_release_date.lte": today.isoformat()}
        add(pages(disc, 12, sort_by="popularity.desc", **common, **{"primary_release_date.gte": "2000-01-01", "vote_count.gte": 3}), f"lang_{lang}")
        add(pages(disc, 4, sort_by="vote_average.desc", **common, **{"vote_count.gte": 25}), f"lang_{lang}")
        add(pages(disc, 8, sort_by="vote_count.desc", **common), f"lang_{lang}")   # the classics everyone knows
        add(pages(disc, 2, sort_by="popularity.desc", with_original_language=lang,
                  **{"primary_release_date.gte": (today + timedelta(days=1)).isoformat()}), "upcoming")
    for lang in WORLD:
        common = {"with_original_language": lang, "primary_release_date.lte": today.isoformat()}
        add(pages(disc, 5, sort_by="vote_count.desc", **common), f"lang_{lang}")
        add(pages(disc, 3, sort_by="popularity.desc", **common, **{"primary_release_date.gte": "2015-01-01",
                                                                   "vote_count.gte": 30}), f"lang_{lang}")
    add(pages(disc, 3, sort_by="popularity.desc", region="IN", with_release_type="2|3",
              **{"release_date.gte": (today + timedelta(days=1)).isoformat()}), "upcoming")
    print(f"  {len(movies)} films; fetching keywords and release dates…")

    def details(mid):
        j = get(f"/movie/{mid}", append_to_response="keywords,release_dates")
        rel = None
        for c in j.get("release_dates", {}).get("results", []):
            if c["iso_3166_1"] == "IN":
                dates = sorted(x["release_date"] for x in c["release_dates"] if x.get("type") in (2, 3))
                rel = dates[0][:10] if dates else None
        return mid, {
            "keywords": [k["name"] for k in j.get("keywords", {}).get("keywords", [])][:20],
            "runtime": j.get("runtime"), "tagline": j.get("tagline"), "imdb_id": j.get("imdb_id"),
            "release_in": rel,
        }

    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, (mid, d) in enumerate(pool.map(details, list(movies)), 1):
            movies[mid].update(d)
            if i % 250 == 0:
                print(f"  {i}/{len(movies)}")

    genre_names = {g["id"]: g["name"] for g in get("/genre/movie/list")["genres"]}
    keep = ("id", "title", "original_title", "original_language", "release_date", "release_in", "overview",
            "poster_path", "backdrop_path", "vote_average", "vote_count", "popularity", "keywords",
            "runtime", "tagline", "imdb_id")
    out = []
    for m in movies.values():
        row = {k: m.get(k) for k in keep}
        row["genres"] = [genre_names.get(g) for g in m.get("genre_ids", []) if g in genre_names]
        out.append(row)
    # Additive: films from earlier snapshots stay in the catalogue (users may have rated or saved
    # them); only their list placement changes. Fresh rows replace stale copies of the same film.
    have = {row["id"] for row in out}
    kept = []
    for snap in (LIVE_FRESH_PATH, FRESH_PATH):   # newest copy of each film wins
        for row in (load_fresh(snap) or {}).get("movies", []):
            if row.get("id") not in have:
                have.add(row["id"])
                kept.append(row)
    out += kept
    if kept:
        print(f"Kept {len(kept)} films from the previous snapshot")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = out_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"fetched": stamp, "lists": lists, "movies": out},
                              ensure_ascii=False, separators=(",", ":")))
    tmp.replace(out_path)
    print(f"Saved {len(out)} films → {out_path}")


if __name__ == "__main__":
    main()
