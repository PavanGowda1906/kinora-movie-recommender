"""Data loading, cleaning and train/test splitting for the MovieLens dataset."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "ml-latest-small"
FRESH_PATH = Path(__file__).resolve().parent.parent / "catalog" / "fresh.json"      # committed snapshot
LIVE_FRESH_PATH = Path(__file__).resolve().parent.parent / "data" / "fresh.json"   # written by auto-refresh
ML_END = "2018-09-01"          # last MovieLens rating; TMDB fills in everything after
FRESH_OFFSET = 10_000_000      # catalogue id = FRESH_OFFSET + TMDB id, never collides with MovieLens ids
TV_OFFSET = 20_000_000         # series: TV_OFFSET + TMDB TV id (TMDB's TV ids are a separate namespace)
TV_GENRES = {"Action & Adventure": ["Action", "Adventure"], "Sci-Fi & Fantasy": ["Sci-Fi", "Fantasy"],
             "War & Politics": ["War"], "Kids": ["Children"], "Family": ["Children"]}
LANGUAGES = {"en": "English", "hi": "Hindi", "kn": "Kannada", "te": "Telugu", "ta": "Tamil", "ml": "Malayalam",
             "ko": "Korean", "ja": "Japanese", "es": "Spanish", "fr": "French", "zh": "Chinese",
             "it": "Italian", "de": "German", "pt": "Portuguese", "tr": "Turkish", "th": "Thai", "ru": "Russian",
             "mr": "Marathi", "bn": "Bengali", "pa": "Punjabi"}
TMDB_GENRES = {"Science Fiction": "Sci-Fi", "Family": "Children", "Music": "Musical", "History": "Drama",
               "TV Movie": None}

_YEAR_RE = re.compile(r"\((\d{4})\)\s*$")


@dataclass
class Dataset:
    movies: pd.DataFrame   # movieId, title, clean_title, year, genres(list), tags(list), tmdbId, imdbId
    ratings: pd.DataFrame  # userId, movieId, rating, timestamp


def _split_title(title: str) -> tuple[str, int | None]:
    m = _YEAR_RE.search(title)
    if not m:
        return title.strip(), None
    clean = title[: m.start()].strip()
    # MovieLens stores "Matrix, The" — move the article back to the front.
    for art in ("The", "A", "An", "Les", "La", "Le", "Il", "Das", "Die", "El"):
        suffix = f", {art}"
        if clean.endswith(suffix):
            clean = f"{art} {clean[: -len(suffix)]}"
            break
    return clean, int(m.group(1))


def load(data_dir: Path = DATA_DIR) -> Dataset:
    movies = pd.read_csv(data_dir / "movies.csv")
    ratings = pd.read_csv(data_dir / "ratings.csv")
    tags = pd.read_csv(data_dir / "tags.csv")
    links = pd.read_csv(data_dir / "links.csv")

    # --- cleaning ---------------------------------------------------------
    movies = movies.drop_duplicates("movieId")
    parts = movies["title"].map(_split_title)
    movies["clean_title"] = parts.map(lambda p: p[0])
    movies["year"] = parts.map(lambda p: p[1])
    movies["genres"] = movies["genres"].fillna("").map(
        lambda g: [] if g in ("", "(no genres listed)") else g.split("|")
    )

    tags["tag"] = tags["tag"].astype(str).str.strip().str.lower()
    tags = tags[tags["tag"].str.len() > 1]
    tag_lists = tags.groupby("movieId")["tag"].apply(lambda s: sorted(set(s)))
    movies["tags"] = movies["movieId"].map(tag_lists).map(lambda t: t if isinstance(t, list) else [])

    movies = movies.merge(links, on="movieId", how="left")
    movies["tmdbId"] = movies["tmdbId"].astype("Int64")

    movies["lang"] = None
    movies["source"] = "movielens"

    ratings = ratings.dropna().drop_duplicates(["userId", "movieId"], keep="last")
    ratings = ratings[ratings["movieId"].isin(movies["movieId"])]
    return Dataset(movies=movies.reset_index(drop=True), ratings=ratings.reset_index(drop=True))


def load_fresh(path: Path | None = None) -> dict | None:
    """The TMDB snapshot; by default the newer of the committed one and the auto-refreshed one."""
    paths = [path] if path else [LIVE_FRESH_PATH, FRESH_PATH]
    best = None
    for p in paths:
        if not p.exists():
            continue
        try:
            j = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if best is None or str(j.get("fetched", "")) > str(best.get("fetched", "")):
            best = j
    return best


def with_fresh(movies: pd.DataFrame, fresh: dict | None = None) -> pd.DataFrame:
    """Append the TMDB snapshot (recent + Indian-language films) to the MovieLens catalogue.

    Films MovieLens already has keep their row and only gain TMDB fields. New ones get
    genres mapped to the MovieLens vocabulary, keywords as tags, and a language tag, so
    the TF-IDF content model can relate them to everything else. They have no ratings.
    """
    fresh = load_fresh() if fresh is None else fresh
    movies = movies.copy()
    for col in ("tmdb_rating", "tmdb_votes", "popularity"):
        movies[col] = np.nan
    movies["release_date"] = None
    if not fresh:
        return movies
    by_tmdb = {int(t): i for i, t in movies["tmdbId"].items() if pd.notna(t)}
    rows = []
    for m in fresh["movies"]:
        lang = m.get("original_language")
        info = {"lang": lang, "tmdb_rating": (m.get("vote_average") or 0) / 2, "tmdb_votes": m.get("vote_count") or 0,
                "popularity": m.get("popularity") or 0, "release_date": m.get("release_in") or m.get("release_date")}
        if m["id"] in by_tmdb:
            i = by_tmdb[m["id"]]
            for k, v in info.items():
                movies.at[i, k] = v
            continue
        genres = [TMDB_GENRES.get(g, g) for g in m.get("genres", [])]
        tags = sorted({k.lower() for k in m.get("keywords") or []})
        if lang in LANGUAGES and lang != "en":
            tags.append(f"{LANGUAGES[lang].lower()} cinema")
        rel = info["release_date"] or ""
        imdb = m.get("imdb_id") or ""
        rows.append({
            "movieId": FRESH_OFFSET + m["id"], "title": m["title"], "clean_title": m["title"],
            "year": int(rel[:4]) if rel[:4].isdigit() else None,
            "genres": list(dict.fromkeys(g for g in genres if g)), "tags": tags,
            "imdbId": int(imdb[2:]) if imdb.startswith("tt") and imdb[2:].isdigit() else np.nan,
            "tmdbId": m["id"], "source": "tmdb", "original_title": m.get("original_title"), **info,
        })
    # Series: content-only items like new films. They get no tmdbId (that column means a TMDB *movie*
    # id everywhere); their TV id lives in tmdb_tv.
    for m in fresh.get("shows", []):
        lang = m.get("original_language")
        genres = [g for name in m.get("genres", []) for g in TV_GENRES.get(name, [name])]
        tags = sorted({k.lower() for k in m.get("keywords") or []}) + ["tv series"]
        if lang in LANGUAGES and lang != "en":
            tags.append(f"{LANGUAGES[lang].lower()} cinema")
        rel = m.get("first_air_date") or ""
        imdb = m.get("imdb_id") or ""
        rows.append({
            "movieId": TV_OFFSET + m["id"], "title": m["name"], "clean_title": m["name"],
            "year": int(rel[:4]) if rel[:4].isdigit() else None,
            "genres": list(dict.fromkeys(g for g in genres if g)), "tags": tags,
            "imdbId": int(imdb[2:]) if imdb.startswith("tt") and imdb[2:].isdigit() else np.nan,
            "tmdbId": None, "tmdb_tv": m["id"], "kind": "tv", "source": "tmdb",
            "original_title": m.get("original_name"), "lang": lang,
            "tmdb_rating": (m.get("vote_average") or 0) / 2, "tmdb_votes": m.get("vote_count") or 0,
            "popularity": m.get("popularity") or 0, "release_date": rel or None,
            "seasons": m.get("seasons"), "episodes": m.get("episodes"), "status": m.get("status"),
        })
    out = pd.concat([movies, pd.DataFrame(rows)], ignore_index=True)
    out["tmdbId"] = out["tmdbId"].astype("Int64")
    out["kind"] = out["kind"].fillna("movie") if "kind" in out else "movie"
    return out


def train_test_split(ratings: pd.DataFrame, test_frac: float = 0.2, seed: int = 42,
                     min_train: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-user random split so every user keeps history in the training set."""
    rng = np.random.default_rng(seed)
    train_idx, test_idx = [], []
    for _, grp in ratings.groupby("userId"):
        idx = grp.index.to_numpy().copy()
        rng.shuffle(idx)
        n_test = int(round(len(idx) * test_frac))
        n_test = min(n_test, max(0, len(idx) - min_train))
        test_idx.extend(idx[:n_test])
        train_idx.extend(idx[n_test:])
    return ratings.loc[sorted(train_idx)], ratings.loc[sorted(test_idx)]
