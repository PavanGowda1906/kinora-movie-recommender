"""Original language of every MovieLens film, for language-aware ranking.

    python -m scripts.fetch_languages

MovieLens has no language field. This asks TMDB once per film and saves
{tmdbId: "en" | "hi" | "fr" | ...} to catalog/ml_languages.json (committed,
so a fresh clone needs no key). Used only when serving; the trained models
and their metrics do not depend on it.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import requests

from recsys.data import load
from scripts.fetch_fresh import ROOT, get

OUT = ROOT / "catalog" / "ml_languages.json"


def main():
    ids = sorted({int(t) for t in load().movies["tmdbId"].dropna()})
    have = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [t for t in ids if str(t) not in have]
    print(f"{len(ids)} films, {len(todo)} to fetch")

    def one(t):
        try:
            return t, get(f"/movie/{t}").get("original_language")
        except (requests.HTTPError, RuntimeError):
            return t, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for k, (t, lang) in enumerate(pool.map(one, todo), 1):
            if lang:
                have[str(t)] = lang
            if k % 1000 == 0:
                print(f"  {k}/{len(todo)}")
    OUT.write_text(json.dumps(dict(sorted(have.items(), key=lambda kv: int(kv[0]))), separators=(",", ":")))
    print(f"Saved {len(have)} languages → {OUT}")


if __name__ == "__main__":
    main()
