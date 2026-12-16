"""Serve-time recommendation engine: loads trained artifacts once, answers fast."""
from __future__ import annotations

import json
import pickle
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.pipeline import ARTIFACT_DIR

from . import tmdb

MIN_RATINGS_FOR_RECS = 8   # keep obscure, barely-rated titles out of top-N lists
POPULAR_PRIOR = 30         # Bayesian average prior weight
AFFINITY_WEIGHT = 0.75     # top-N re-ranking: predicted rating + neighbourhood affinity


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


class Engine:
    def __init__(self, artifact_dir: Path = ARTIFACT_DIR):
        with open(artifact_dir / "bundle.pkl", "rb") as f:
            b = pickle.load(f)
        self.movies: pd.DataFrame = b["movies"]
        self.cat = b["catalog"]
        self.m = b["models"]
        self.collab_name: str = b["collaborative"]
        self.alpha: float = b["alpha"]
        metrics_path = artifact_dir / "metrics.json"
        self.metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}

        r = b["ratings"]
        idx = self.cat.to_idx(r)
        n = self.cat.n_items
        self.count = np.bincount(idx, minlength=n)
        sums = np.bincount(idx, weights=r["rating"].to_numpy(), minlength=n)
        self.avg = np.divide(sums, self.count, out=np.zeros(n), where=self.count > 0)
        mu = r["rating"].mean()
        self.bayes = (sums + POPULAR_PRIOR * mu) / (self.count + POPULAR_PRIOR)
        # "trending": most-rated during the last 3 years of the dataset
        recent = r["timestamp"] >= r["timestamp"].max() - 3 * 365 * 86400
        rec_counts = np.bincount(idx[recent.to_numpy()], minlength=n)
        self.trend = rec_counts * (self.bayes / 5.0) ** 2
        self._rbm = {int(k): v.to_numpy() for k, v in r.groupby("movieId")["rating"]}

        self.genres_of = self.movies["genres"].tolist()
        self.search_keys = [_norm(t) for t in self.movies["clean_title"]]
        all_genres = sorted({g for gs in self.genres_of for g in gs})
        self.genre_counts = {g: int(sum(g in gs for gs in self.genres_of)) for g in all_genres}
        self.eligible = self.count >= MIN_RATINGS_FOR_RECS

    # ------------------------------------------------------------------ cards
    def card(self, i: int, extra: dict | None = None) -> dict:
        row = self.movies.iloc[i]
        tm = tmdb.lookup(row["tmdbId"])
        d = {
            "id": int(row["movieId"]),
            "title": row["clean_title"],
            "year": None if pd.isna(row["year"]) else int(row["year"]),
            "genres": row["genres"],
            "rating": round(float(self.avg[i]), 2),
            "score": round(float(self.bayes[i]), 2),
            "votes": int(self.count[i]),
            "poster": tm.get("poster"),
            "backdrop": tm.get("backdrop"),
        }
        if extra:
            d.update(extra)
        return d

    def detail(self, movie_id: int) -> dict | None:
        i = self.cat.index.get(movie_id)
        if i is None:
            return None
        row = self.movies.iloc[i]
        tmdb.ensure([row["tmdbId"]], block=True)
        tm = tmdb.lookup(row["tmdbId"])
        d = self.card(i)
        d.update({
            "tags": row["tags"][:12],
            "overview": tm.get("overview"),
            "runtime": tm.get("runtime"),
            "tagline": tm.get("tagline"),
            "imdbId": None if pd.isna(row["imdbId"]) else f"tt{int(row['imdbId']):07d}",
            "tmdbId": None if pd.isna(row["tmdbId"]) else int(row["tmdbId"]),
            "distribution": self._distribution(movie_id),
            "similar": self._more_like_this(i, 12),
            "also_liked": [self.card(j, {"match": round(s, 3)})
                           for j, s in self.m["item_cf"].similar(i, 14)][:12],
        })
        return d

    def _more_like_this(self, i: int, n: int) -> list[dict]:
        """Content neighbours re-ranked by quality, so look-alike flops don't dominate."""
        cands = [(j, s) for j, s in self.m["content"].similar(i, 40) if self.count[j] >= 3]
        cands.sort(key=lambda js: -(js[1] * (self.bayes[js[0]] / 5) ** 3 * np.log1p(self.count[js[0]]) ** 0.5))
        return self._cards([j for j, _ in cands[:n]], lambda j: {"match": round(float(self.m["content"].S[i, j]), 3)})

    def _distribution(self, movie_id: int) -> list[int]:
        r = self._ratings_by_movie().get(movie_id)
        if r is None:
            return [0, 0, 0, 0]
        return [int(x) for x in np.histogram(r, bins=[0, 2.5, 3.5, 4.5, 5.1])[0]]

    def _ratings_by_movie(self):
        return self._rbm

    def _prefetch(self, idxs) -> None:
        tmdb.ensure([self.movies.iloc[i]["tmdbId"] for i in idxs])

    def _cards(self, idxs, extra=None) -> list[dict]:
        idxs = list(idxs)
        self._prefetch(idxs)
        return [self.card(i, extra(i) if extra else None) for i in idxs]

    # ------------------------------------------------------------------ lists
    def _top(self, scores: np.ndarray, n: int, offset: int = 0, mask=None) -> np.ndarray:
        s = np.where(self.eligible if mask is None else mask & self.eligible, scores, -np.inf)
        order = np.argsort(-s)[offset: offset + n]
        return order[np.isfinite(s[order])]

    def _genre_mask(self, genre: str | None) -> np.ndarray | None:
        if not genre:
            return None
        return np.array([genre in gs for gs in self.genres_of])

    def popular(self, n=20, offset=0, genre=None):
        return self._cards(self._top(self.bayes * np.log1p(self.count), n, offset, self._genre_mask(genre)))

    def top_rated(self, n=20, offset=0, genre=None):
        mask = self.count >= 40
        g = self._genre_mask(genre)
        return self._cards(self._top(self.bayes, n, offset, mask if g is None else mask & g))

    def trending(self, n=20, offset=0, genre=None):
        return self._cards(self._top(self.trend, n, offset, self._genre_mask(genre)))

    def hidden_gems(self, n=20, offset=0, genre=None):
        mask = (self.count >= 10) & (self.count <= 40) & (self.avg >= 4.0)
        g = self._genre_mask(genre)
        return self._cards(self._top(self.bayes, n, offset, mask if g is None else mask & g))

    def search(self, q: str, n=24):
        q = _norm(q)
        if not q:
            return []
        words = q.split()
        scores = np.full(self.cat.n_items, -np.inf)
        for i, key in enumerate(self.search_keys):
            if q in key:
                scores[i] = 3 + (key.startswith(q)) + (key == q) * 2
            elif all(w in key for w in words):
                scores[i] = 1
        scores = scores + np.log1p(self.count) * 0.25
        order = np.argsort(-scores)[:n]
        return self._cards([i for i in order if np.isfinite(scores[i])])

    # ------------------------------------------------------- recommendations
    def _vectors(self, ratings: dict[int, float]):
        pairs = [(self.cat.index[m], r) for m, r in ratings.items() if m in self.cat.index]
        idx = np.array([p[0] for p in pairs], dtype=int)
        vals = np.array([p[1] for p in pairs], dtype=float)
        return idx, vals

    def recommend(self, ratings: dict[int, float], n: int = 20, alpha: float | None = None,
                  genres: list[str] | None = None, exclude: set[int] | None = None,
                  model: str = "hybrid", genre: str | None = None) -> dict:
        a = self.alpha if alpha is None else float(np.clip(alpha, 0, 1))
        idx, vals = self._vectors(ratings)
        seen = set(idx.tolist()) | {self.cat.index[m] for m in (exclude or set()) if m in self.cat.index}

        if len(idx) == 0:
            # cold start: popularity, nudged towards the genres picked at onboarding
            score = self.bayes * np.log1p(self.count)
            if genres:
                g = set(genres)
                score = score * np.array([1 + 0.6 * len(g.intersection(gs)) for gs in self.genres_of])
            content = collab = None
            final = score
            mode = "cold_start"
        else:
            content = self.m["content"].predict(idx, vals)
            collab = self.m[self.collab_name].predict(idx, vals)
            if model == "content":
                final = content
            elif model in ("item_cf", "user_cf", "svd"):
                final = self.m[model].predict(idx, vals)
            else:
                pred = a * content + (1 - a) * collab
                final = pred / 5 + AFFINITY_WEIGHT * self._affinity(idx, vals, a)
            if genres:  # tiny tie-breaker for declared tastes
                g = set(genres)
                final = final + np.array([0.04 * len(g.intersection(gs)) for gs in self.genres_of])
            mode = model

        mask = np.ones(self.cat.n_items, bool)
        if seen:
            mask[list(seen)] = False
        gm = self._genre_mask(genre)
        if gm is not None:
            mask &= gm
        top = self._top(final, n, mask=mask)

        liked = idx[vals >= 3.5] if len(idx) else idx

        def extra(i):
            e = {}
            if content is not None:
                p = a * content[i] + (1 - a) * collab[i] if model == "hybrid" else final[i]
                e["predicted"] = round(float(np.clip(p, 0.5, 5)), 2)
                e["content_score"] = round(float(content[i]), 2)
                e["collab_score"] = round(float(collab[i]), 2)
                e["reason"] = self._reason(i, liked if len(liked) else idx)
            else:
                e["reason"] = {"type": "popular", "text": "Popular with movie lovers"}
            return e

        return {
            "mode": mode,
            "alpha": a,
            "collaborative": self.collab_name,
            "n_ratings": int(len(idx)),
            "items": self._cards(top, extra),
        }

    def _affinity(self, idx: np.ndarray, vals: np.ndarray, a: float) -> np.ndarray:
        """Top-N item-based scoring (Deshpande & Karypis 2004), blended with the same alpha.

        Predicted ratings alone favour universally acclaimed films for every user;
        summing neighbour similarity to the movies the user liked brings their taste
        to the front of the list. Ratings below ~3 push similar titles down.
        """
        like = np.zeros(self.cat.n_items)
        like[idx] = np.clip(vals - 2.75, -1, None)
        ac = self.m["content"].S @ like
        af = self.m["item_cf"].S @ like
        norm = lambda x: x / (np.abs(x).max() + 1e-9)  # noqa: E731
        return a * norm(ac) + (1 - a) * norm(af)

    def _reason(self, i: int, liked: np.ndarray) -> dict:
        c = self.m["content"].explain(i, liked)
        f = self.m["item_cf"].explain(i, liked)
        if f and (not c or f[1] * 1.2 >= c[1]):
            return {"type": "collaborative", "text": f"Fans of {self.movies.iloc[f[0]]['clean_title']} loved this",
                    "movieId": int(self.cat.movie_ids[f[0]])}
        if c:
            return {"type": "content", "text": f"Because you liked {self.movies.iloc[c[0]]['clean_title']}",
                    "movieId": int(self.cat.movie_ids[c[0]])}
        gs = self.genres_of[i]
        return {"type": "taste", "text": f"Matches your taste in {gs[0]}" if gs else "Picked for you"}

    def onboarding_pool(self, n: int = 36) -> list[dict]:
        """Well-known, polarising-enough titles across genres for the first-run picker."""
        score = np.log1p(self.count) * self.bayes
        picked, per_genre = [], {}
        for i in np.argsort(-score):
            if len(picked) >= n:
                break
            g = self.genres_of[i][0] if self.genres_of[i] else "Other"
            if per_genre.get(g, 0) >= 6:
                continue
            per_genre[g] = per_genre.get(g, 0) + 1
            picked.append(i)
        return self._cards(picked)

    def taste_profile(self, ratings: dict[int, float]) -> dict:
        idx, vals = self._vectors(ratings)
        if len(idx) == 0:
            return {"genres": [], "average": None, "count": 0}
        weights = {}
        for i, v in zip(idx, vals):
            for g in self.genres_of[i]:
                weights[g] = weights.get(g, 0) + (v - 2.5)
        top = sorted(weights.items(), key=lambda kv: -kv[1])[:6]
        return {"genres": [{"genre": g, "weight": round(w, 2)} for g, w in top if w > 0],
                "average": round(float(vals.mean()), 2), "count": int(len(idx))}
