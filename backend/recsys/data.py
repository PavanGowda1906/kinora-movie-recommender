"""Data loading, cleaning and train/test splitting for the MovieLens dataset."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "ml-latest-small"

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

    ratings = ratings.dropna().drop_duplicates(["userId", "movieId"], keep="last")
    ratings = ratings[ratings["movieId"].isin(movies["movieId"])]
    return Dataset(movies=movies.reset_index(drop=True), ratings=ratings.reset_index(drop=True))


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
