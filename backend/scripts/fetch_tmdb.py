"""Prefetch posters, backdrops and overviews from TMDB into data/tmdb_cache.json.

    TMDB_API_KEY=xxxx python -m scripts.fetch_tmdb            # most popular 3000 titles
    TMDB_API_KEY=xxxx python -m scripts.fetch_tmdb --all      # entire catalogue (~9.7k)

The API also fetches missing titles lazily while you browse, so this is optional.
"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import tmdb  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=3000)
    args = ap.parse_args()
    if not tmdb.enabled():
        sys.exit("Set TMDB_API_KEY (v3 key) or TMDB_READ_TOKEN (v4 token) in backend/.env first.")

    data = ROOT / "data" / "ml-latest-small"
    links = pd.read_csv(data / "links.csv").dropna(subset=["tmdbId"])
    counts = pd.read_csv(data / "ratings.csv")["movieId"].value_counts()
    links["n"] = links["movieId"].map(counts).fillna(0)
    links = links.sort_values("n", ascending=False)
    ids = [str(int(t)) for t in links["tmdbId"]]
    if not args.all:
        ids = ids[: args.limit]
    todo = [i for i in ids if i not in tmdb._cache]
    print(f"{len(ids) - len(todo)} cached, fetching {len(todo)}…")

    session = requests.Session()
    done = 0
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = {pool.submit(tmdb.fetch_one, i, session): i for i in todo}
        for f in as_completed(futures):
            res = f.result()
            if res is not None:
                tmdb._cache[futures[f]] = res
            done += 1
            if done % 200 == 0:
                tmdb.save()
                print(f"  {done}/{len(todo)}")
    tmdb.save()
    print(f"Done. {sum(1 for v in tmdb._cache.values() if v.get('poster_path'))} posters cached → {tmdb.CACHE_PATH}")


if __name__ == "__main__":
    main()
