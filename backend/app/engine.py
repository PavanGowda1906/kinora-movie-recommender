"""Serve-time recommendation engine: loads trained artifacts once, answers fast.

The catalogue has two layers:
* MovieLens films (up to 2018) with community ratings: these drive collaborative filtering.
* A TMDB snapshot of recent and Indian-language films with no MovieLens ratings. They are
  cold-start items: the hybrid scores them through the content model, and lists rank them
  by TMDB votes and popularity.
"""
from __future__ import annotations

import json
import pickle
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.data import FRESH_OFFSET, LANGUAGES, load_fresh
from recsys.models import AFFINITY_WEIGHT, neighbourhood_affinity
from recsys.pipeline import ARTIFACT_DIR

from . import tmdb
from .search import TitleIndex, normalize

MIN_RATINGS_FOR_RECS = 8   # keep obscure, barely-rated MovieLens titles out of top-N lists
MIN_TMDB_VOTES = 5         # same idea for TMDB-only films
POPULAR_PRIOR = 30         # Bayesian average prior weight
TMDB_PRIOR, TMDB_MEAN = 25, 3.2
INDIAN = ("hi", "kn", "te", "ta", "ml")
LANG_BOOST = 0.3           # ranking bonus for a language the user picked (or mostly rates)
FRESH_YEARS = 3            # "new" = released in the last three years
FRANCHISE_CAP = 2          # at most this many films of one series in a recommendation list
ML_LANGUAGES = Path(__file__).resolve().parent.parent / "catalog" / "ml_languages.json"


def franchise_key(title: str) -> str:
    """'Toy Story 3' / 'K.G.F: Chapter 2' / 'The Godfather: Part II' -> one key per series."""
    toks = normalize(re.split(r":| - ", title)[0])
    if len(toks) > 1 and toks[0] in ("the", "a", "an"):
        toks = toks[1:]
    while len(toks) > 1 and (toks[-1].isdigit() or toks[-1] in ("part", "chapter", "vol", "volume")):
        toks = toks[:-1]
    return " ".join(toks)


# Display names for filtering (the training-side LANGUAGES table only drives "<language> cinema" tags).
LANG_NAMES = {**LANGUAGES, "it": "Italian", "de": "German", "ru": "Russian", "pt": "Portuguese", "sv": "Swedish",
              "da": "Danish", "no": "Norwegian", "fi": "Finnish", "nl": "Dutch", "pl": "Polish", "tr": "Turkish",
              "fa": "Persian", "ar": "Arabic", "he": "Hebrew", "th": "Thai", "id": "Indonesian", "cs": "Czech",
              "hu": "Hungarian", "el": "Greek", "ro": "Romanian", "uk": "Ukrainian", "mr": "Marathi",
              "bn": "Bengali", "pa": "Punjabi", "gu": "Gujarati", "tl": "Filipino", "vi": "Vietnamese",
              "ms": "Malay", "or": "Odia", "is": "Icelandic", "sr": "Serbian", "hr": "Croatian", "et": "Estonian"}


def lang_name(code: str | None) -> str | None:
    return LANG_NAMES.get(code) if code else None


_ARTICLES = ("The", "A", "An", "Les", "La", "Le", "Il", "Das", "Die", "Der", "El", "L'")


def display_title(t: str) -> str:
    """MovieLens style "Boot, Das (Boat, The)" -> "Das Boot" for display (search keeps the full form)."""
    m = re.match(r"^(.+?) \((?:a\.k\.a\. )?[^()]+\)$", t)
    if m:
        t = m.group(1)
    for art in _ARTICLES:
        if t.endswith(f", {art}"):
            return f"{art} {t[: -len(art) - 2]}"
    return t


def _pct(x: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Percentile rank of x within mask (0..1), zero outside it."""
    out = np.zeros(len(x))
    idx = np.flatnonzero(mask)
    if len(idx):
        out[idx[np.argsort(x[idx])]] = np.linspace(0, 1, len(idx))
    return out


class Engine:
    def __init__(self, artifact_dir: Path = ARTIFACT_DIR):
        with open(artifact_dir / "bundle.pkl", "rb") as f:
            b = pickle.load(f)
        self.movies: pd.DataFrame = b["movies"].reset_index(drop=True)
        self.cat = b["catalog"]
        self.m = b["models"]
        self.collab_name: str = b["collaborative"]
        self.alpha: float = b["alpha"]
        metrics_path = artifact_dir / "metrics.json"
        self.metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
        mv = self.movies
        n = self.cat.n_items

        # ---- MovieLens community stats
        r = b["ratings"]
        idx = self.cat.to_idx(r)
        self.count = np.bincount(idx, minlength=n)
        sums = np.bincount(idx, weights=r["rating"].to_numpy(), minlength=n)
        self.avg = np.divide(sums, self.count, out=np.zeros(n), where=self.count > 0)
        mu = r["rating"].mean()
        self.bayes = (sums + POPULAR_PRIOR * mu) / (self.count + POPULAR_PRIOR)
        recent = r["timestamp"] >= r["timestamp"].max() - 3 * 365 * 86400
        self.trend = np.bincount(idx[recent.to_numpy()], minlength=n) * (self.bayes / 5.0) ** 2
        self._rbm = {int(k): v.to_numpy() for k, v in r.groupby("movieId")["rating"]}

        # ---- TMDB layer
        col = lambda c, d: mv[c].to_numpy() if c in mv else np.full(n, d)  # noqa: E731
        self.lang = np.array([x if isinstance(x, str) else "" for x in col("lang", "")], dtype=object)
        if ML_LANGUAGES.exists():   # MovieLens has no language field; backfilled from TMDB (serving only)
            ml_lang = json.loads(ML_LANGUAGES.read_text())
            for i, t in enumerate(mv["tmdbId"]):
                if not self.lang[i] and pd.notna(t):
                    code = ml_lang.get(str(int(t)), "")
                    self.lang[i] = "zh" if code == "cn" else code   # TMDB uses cn for Cantonese titles
        # series (kind "tv") are content-only items with their own TMDB id namespace
        self.kind = np.array([k if isinstance(k, str) else "movie" for k in col("kind", "movie")], dtype=object)
        self.is_tv = self.kind == "tv"
        self.tmdb_tv = [int(t) if isinstance(t, (int, float)) and not pd.isna(t) else None for t in col("tmdb_tv", None)]
        self.tmdb_rating = np.nan_to_num(col("tmdb_rating", np.nan).astype(float))
        self.tmdb_votes = np.nan_to_num(col("tmdb_votes", np.nan).astype(float))
        self.popularity = np.nan_to_num(col("popularity", np.nan).astype(float))
        self.release = np.array([x if isinstance(x, str) else "" for x in col("release_date", "")], dtype=object)
        self.year = np.array([0 if pd.isna(y) else int(y) for y in mv["year"]])
        self.cold = self.count == 0
        today = date.today().isoformat()
        self.released = np.array([not d or d <= today for d in self.release])
        tm_q = (self.tmdb_rating * self.tmdb_votes + TMDB_PRIOR * TMDB_MEAN) / (self.tmdb_votes + TMDB_PRIOR)
        # one quality score and one vote count across both layers
        self.quality = np.where(self.cold, tm_q, self.bayes)
        self.votes = np.where(self.cold, self.tmdb_votes, self.count).astype(int)
        self.rating = np.where(self.cold, self.tmdb_rating, self.avg)
        # for "top rated" sorting: a much stronger prior on TMDB scores so a few hundred early votes
        # on a brand-new release can't outrank long-established classics
        self.rating_rank = np.where(self.cold, (self.tmdb_rating * self.tmdb_votes + 300 * TMDB_MEAN)
                                    / (self.tmdb_votes + 300), self.bayes)
        listable = ((self.count >= MIN_RATINGS_FOR_RECS) |
                    (self.cold & (self.tmdb_votes >= MIN_TMDB_VOTES))) & self.released
        # `eligible` = films. Every existing list, rail and recommendation stays films-only; series
        # are opted into explicitly (kind="tv") through eligible_for().
        self.eligible = listable & ~self.is_tv
        self.eligible_tv = listable & self.is_tv & (self.tmdb_votes >= 20)
        is_ml = ~self.cold
        self.pop_rank = np.maximum(_pct(self.bayes * np.log1p(self.count), is_ml & self.eligible),
                                   _pct(self.quality * np.log1p(self.tmdb_votes), self.cold & self.eligible))
        self.pop_rank = np.where(self.is_tv, _pct(self.quality * np.log1p(self.tmdb_votes), self.eligible_tv),
                                 self.pop_rank)
        # Cold items have no MovieLens item bias, so every model predicts them at the user's
        # average. TMDB's (shrunk) rating stands in as their item bias.
        self.prior_bias = np.where(self.cold, self.quality - TMDB_MEAN, 0.0)
        self.is_new = self.year >= date.today().year - FRESH_YEARS

        self.by_tmdb = {int(t): i for i, t in enumerate(mv["tmdbId"]) if pd.notna(t)}
        self.by_tmdb_tv = {t: i for i, t in enumerate(self.tmdb_tv) if t is not None}
        self.lists = {k: [(self.by_tmdb_tv if k.startswith("tv_") else self.by_tmdb)[t] for t in v
                          if t in (self.by_tmdb_tv if k.startswith("tv_") else self.by_tmdb)]
                      for k, v in b.get("lists", {}).items()}
        fresh = load_fresh() or {}
        self.fetched = b.get("fetched") or fresh.get("fetched")
        self._now_playing = set(self.lists.get("now_playing", []))
        for kind, rows in (("", fresh.get("movies", [])), ("tv", fresh.get("shows", []))):
            for m in rows:   # posters/overviews for TMDB-only titles without a network call
                k = f"{kind}{m['id']}"
                if k not in tmdb._cache:
                    tmdb._cache[k] = {x: m.get(x) for x in ("poster_path", "backdrop_path", "overview", "runtime", "tagline")}

        self.genres_of = mv["genres"].tolist()
        self.titles = [display_title(t) if not c else t for t, c in zip(mv["clean_title"], self.cold)]
        orig = mv["original_title"] if "original_title" in mv else pd.Series([None] * n)
        self.franchise = [franchise_key(t) for t in self.titles]
        self.title_index = TitleIndex(
            [[d, t, o if isinstance(o, str) else None] for d, t, o in zip(self.titles, mv["clean_title"], orig)],
            self.year, self.pop_rank)
        all_genres = sorted({g for gs in self.genres_of for g in gs})
        self.genre_counts = {g: int(sum(g in gs for gs in self.genres_of)) for g in all_genres}
        present = set(self.lang) - {""}
        self.languages = [{"code": c, "name": LANGUAGES[c]} for c in INDIAN + ("en",) if c in present]
        self.all_languages = self.languages_for(self.eligible, 10)

    # ------------------------------------------------------------------ cards
    def card(self, i: int, extra: dict | None = None) -> dict:
        row = self.movies.iloc[i]
        tm = tmdb.lookup(self.tkey(i))
        d = {
            "id": int(row["movieId"]),
            "title": self.titles[i],
            "year": int(self.year[i]) or None,
            "genres": row["genres"],
            "rating": round(float(self.rating[i]), 2),
            "score": round(float(self.quality[i]), 2),
            "votes": int(self.votes[i]),
            "lang": self.lang[i] or None,
            "source": "tmdb" if self.cold[i] else "movielens",
            "release_date": self.release[i] or None,
            "kind": self.kind[i],
            "poster": tm.get("poster"),
            "backdrop": tm.get("backdrop"),
        }
        if extra:
            d.update(extra)
        return d

    def languages_for(self, mask: np.ndarray, min_count: int) -> list[dict]:
        counts = pd.Series(self.lang[mask & (self.lang != "")]).value_counts()
        return [{"code": c, "name": LANG_NAMES[c], "count": int(k)}
                for c, k in counts.items() if c in LANG_NAMES and k >= min_count]

    def tkey(self, i: int) -> str | None:
        """TMDB cache key: the movie id, or "tv<id>" for a series."""
        if self.is_tv[i]:
            return f"tv{self.tmdb_tv[i]}" if self.tmdb_tv[i] is not None else None
        t = self.movies.iloc[i]["tmdbId"]
        return None if pd.isna(t) else str(int(t))

    def eligible_for(self, kind: str | None) -> np.ndarray:
        return self.eligible_tv if kind == "tv" else (self.eligible | self.eligible_tv) if kind == "any" else self.eligible

    def in_theatres(self, i: int) -> bool:
        """Showing in Indian cinemas per the latest TMDB 'now playing' list, and released in the last 10 weeks."""
        if i not in self._now_playing or not self.released[i] or not self.release[i]:
            return False
        return self.release[i] >= (date.today() - timedelta(days=70)).isoformat()

    def tmdb_id(self, movie_id: int) -> str | None:
        """TMDB cache key for a catalogue id ("123" film, "tv123" series)."""
        i = self.cat.index.get(movie_id)
        return None if i is None else self.tkey(i)

    def filmography(self, credits: list[dict]) -> list[dict]:
        """Map a person's TMDB credits onto catalogue films, newest first."""
        rows = []
        for c in credits:
            i = (self.by_tmdb_tv if c.get("kind") == "tv" else self.by_tmdb).get(int(c["tmdb_id"]))
            if i is not None:
                roles = [r for r in dict.fromkeys(c["roles"]) if r]
                rows.append((i, " · ".join(roles[:2])))
        rows.sort(key=lambda r: (-(self.year[r[0]] if self.year[r[0]] > 0 else 0), -self.pop_rank[r[0]]))
        tmdb.ensure([self.tkey(i) for i, _ in rows])
        return [self.card(i, {"role": role}) for i, role in rows]

    def detail(self, movie_id: int) -> dict | None:
        i = self.cat.index.get(movie_id)
        if i is None:
            return None
        row = self.movies.iloc[i]
        tmdb.ensure([self.tkey(i)], block=True)
        tm = tmdb.lookup(self.tkey(i))
        d = self.card(i)
        d.update({
            "tags": [t for t in row["tags"] if not t.endswith(" cinema")][:12],
            "language": lang_name(self.lang[i]),
            "overview": tm.get("overview"),
            "runtime": tm.get("runtime"),
            "tagline": tm.get("tagline"),
            "imdbId": None if pd.isna(row["imdbId"]) else f"tt{int(row['imdbId']):07d}",
            "tmdbId": None if pd.isna(row["tmdbId"]) else int(row["tmdbId"]),
            "tmdb_url": (f"https://www.themoviedb.org/tv/{self.tmdb_tv[i]}" if self.is_tv[i] else
                         f"https://www.themoviedb.org/movie/{int(row['tmdbId'])}" if pd.notna(row["tmdbId"]) else None),
            "in_theatres": self.in_theatres(i),
            "distribution": self._distribution(movie_id),
            "similar": self._more_like_this(i, 12),
            "also_liked": [self.card(j, {"match": round(s, 3)})
                           for j, s in self.m["item_cf"].similar(i, 14)][:12],
        })
        if self.is_tv[i]:
            d.update({k: (None if pd.isna(row.get(k)) else (int(row[k]) if k != "status" else row[k]))
                      for k in ("seasons", "episodes", "status")})
        return d

    def _more_like_this(self, i: int, n: int) -> list[dict]:
        """Content neighbours re-ranked by quality, so look-alike flops don't dominate."""
        S = self.m["content"].S
        ok = self.eligible_tv if self.is_tv[i] else self.eligible   # series suggest series, films suggest films
        cands = [(j, s) for j, s in self.m["content"].similar(i, 40) if ok[j]]
        if len(cands) < n:  # thin neighbourhood (new films): widen with a direct TF-IDF cosine
            X = self.m["content"].X
            sims = (X @ X[i].T).toarray().ravel()
            sims[i] = 0
            have = {j for j, _ in cands}
            cands += [(int(j), float(sims[j])) for j in np.argsort(-sims)[:200] if ok[j] and j not in have]
        cands.sort(key=lambda js: -(js[1] * (self.quality[js[0]] / 5) ** 3 * np.log1p(self.votes[js[0]]) ** 0.5))
        top = cands[:n]
        return self._cards([j for j, _ in top], lambda j: {"match": round(float(S[i, j] or dict(top).get(j, 0)), 3)})

    def _distribution(self, movie_id: int) -> list[int]:
        r = self._rbm.get(movie_id)
        if r is None:
            return [0, 0, 0, 0]
        return [int(x) for x in np.histogram(r, bins=[0, 2.5, 3.5, 4.5, 5.1])[0]]

    def _prefetch(self, idxs) -> None:
        tmdb.ensure([self.tkey(i) for i in idxs])

    def _cards(self, idxs, extra=None) -> list[dict]:
        idxs = list(idxs)
        self._prefetch(idxs)
        return [self.card(i, extra(i) if extra else None) for i in idxs]

    # ------------------------------------------------------------------ lists
    def _top(self, scores: np.ndarray, n: int, offset: int = 0, mask=None, pool=None) -> np.ndarray:
        base = self.eligible if pool is None else pool
        s = np.where(base if mask is None else mask & base, scores, -np.inf)
        order = np.argsort(-s)[offset: offset + n]
        return order[np.isfinite(s[order])]

    def _genre_mask(self, genre: str | None) -> np.ndarray | None:
        if not genre:
            return None
        return np.array([genre in gs for gs in self.genres_of])

    def _and(self, *masks):
        out = np.ones(self.cat.n_items, bool)
        for m in masks:
            if m is not None:
                out &= m
        return out

    # MovieLens community lists (all-time)
    def popular(self, n=20, offset=0, genre=None):
        return self._cards(self._top(self.bayes * np.log1p(self.count), n, offset, self._genre_mask(genre)))

    def top_rated(self, n=20, offset=0, genre=None):
        return self._cards(self._top(self.bayes, n, offset, self._and(self.count >= 40, self._genre_mask(genre))))

    def hidden_gems(self, n=20, offset=0, genre=None):
        mask = (self.count >= 10) & (self.count <= 40) & (self.avg >= 4.0)
        return self._cards(self._top(self.bayes, n, offset, self._and(mask, self._genre_mask(genre))))

    # ---- browse: one sortable, filterable view over both catalogue layers
    SORTS = ("popular", "rating", "newest", "oldest", "trending", "title")

    def browse(self, n=24, offset=0, genre=None, lang=None, sort="popular", year_from=None, year_to=None,
               min_rating=None, kind=None, prefer: list[str] | None = None) -> list[dict]:
        """Filter by genre / language / year range / minimum rating / kind, then sort.

        Every sort uses signals both layers have (percentile popularity, Bayesian quality, release
        date), so new and non-English films compete fairly, and ties break on catalogue order so
        infinite scroll never repeats a film.
        """
        mask = self._and(self.eligible_for(kind), self._genre_mask(genre), self.lang == lang if lang else None,
                         self.year >= year_from if year_from else None,
                         (self.year <= year_to) & (self.year > 0) if year_to else None,
                         self.quality >= min_rating if min_rating else None)
        if sort == "rating":   # needs real support behind the average
            mask = mask & ((self.count >= 25) | (self.cold & (self.tmdb_votes >= 80)))
        idx = np.flatnonzero(mask)
        tie = idx  # stable final key
        date_key = np.array([self.release[i] or (f"{self.year[i]:04d}-07-01" if self.year[i] else "") for i in idx])
        if sort == "rating":
            order = np.lexsort((tie, -self.pop_rank[idx], -np.round(self.rating_rank[idx], 3)))
        elif sort in ("newest", "oldest"):
            dk = np.unique(date_key, return_inverse=True)[1]
            order = np.lexsort((tie, -self.pop_rank[idx], -dk if sort == "newest" else dk))
        elif sort == "trending":
            order = np.lexsort((tie, -self.pop_rank[idx], -self.popularity[idx]))
        elif sort == "title":
            keys = np.array([self.titles[i].lower() for i in idx])
            order = np.lexsort((tie, keys))
        else:
            pop = self.pop_rank[idx] + (0.15 * np.isin(self.lang[idx], prefer) if prefer else 0)
            order = np.lexsort((tie, -pop))
        ranked = idx[order]
        if sort == "popular" and not lang:
            ranked = self._mix_languages(ranked, boost=prefer)
        page = ranked[offset: offset + n]
        tmdb.ensure([self.tkey(int(i)) for i in page])
        return [self.card(int(i)) for i in page]

    def _mix_languages(self, ranked: np.ndarray, window: int = 10, cap: int = 5, boost=None) -> np.ndarray:
        """Keep popularity order, but no language takes more than `cap` of every `window` slots
        (otherwise English, ~80% of the catalogue, fills every genre page)."""
        score = self.pop_rank + (0.15 * np.isin(self.lang, boost) if boost else 0)
        queues: dict[str, list[int]] = {}
        for i in ranked:
            queues.setdefault(self.lang[i] or "?", []).append(int(i))
        heads = {k: 0 for k in queues}
        out: list[int] = []
        recent: list[str] = []
        while len(out) < len(ranked):
            best = None
            for k, q in queues.items():
                h = heads[k]
                if h >= len(q):
                    continue
                if recent[-(window - 1):].count(k) >= cap and any(
                        heads[o] < len(queues[o]) for o in queues if o != k and recent[-(window - 1):].count(o) < cap):
                    continue
                if best is None or score[q[h]] > score[queues[best][heads[best]]] or (
                        score[q[h]] == score[queues[best][heads[best]]] and q[h] < queues[best][heads[best]]):
                    best = k
            out.append(queues[best][heads[best]])
            heads[best] += 1
            recent.append(best)
        return np.array(out, dtype=int)

    def series(self, n=20, offset=0, genre=None):
        """Trending and popular-in-India series, then the best-known ones."""
        hot = [i for i in dict.fromkeys(self.lists.get("tv_trending", [])) if self.eligible_tv[i]]
        order = sorted(hot, key=lambda i: -self.pop_rank[i])     # what's on now, best-loved first
        rest = np.flatnonzero(self.eligible_tv)
        order += [int(i) for i in rest[np.argsort(-self.pop_rank[rest])] if int(i) not in set(order)]
        return self._ordered([i for i in order if self.eligible_tv[i]], n, offset, genre)

    # TMDB-driven lists (now)
    def _ordered(self, idxs, n, offset, genre, released_only=True):
        gm = self._genre_mask(genre)
        keep = [i for i in idxs if (gm is None or gm[i]) and (self.released[i] or not released_only)]
        return self._cards(keep[offset: offset + n])

    def trending(self, n=20, offset=0, genre=None):
        if not self.lists.get("trending"):
            return self._cards(self._top(self.trend, n, offset, self._genre_mask(genre)))
        order = list(dict.fromkeys(self.lists["trending"] + self.lists.get("now_playing", [])))
        return self._ordered(order, n, offset, genre)

    def new_releases(self, n=20, offset=0, genre=None, lang=None):
        cutoff = (date.today() - timedelta(days=150)).isoformat()
        mask = self._and(np.array([bool(d) and d >= cutoff for d in self.release]), self.released, ~self.is_tv,
                         self.tmdb_votes >= 1, self._genre_mask(genre), self.lang == lang if lang else None)
        order = np.flatnonzero(mask)
        order = order[np.argsort(-self.popularity[order])]
        return self._cards(order[offset: offset + n])

    def by_language(self, lang: str, n=20, offset=0, genre=None):
        """Buzz now (TMDB popularity) blended with lasting quality, recent years first."""
        mask = self._and(self.lang == lang, self.eligible, self._genre_mask(genre))
        score = (0.5 * _pct(self.popularity, mask) + 0.3 * _pct(self.quality * np.log1p(self.votes), mask)
                 + 0.2 * _pct(self.year.astype(float), mask))
        return self._cards(self._top(score, n, offset, mask))

    def search(self, q: str, n=24):
        return self._cards(self.title_index.search(q, n))

    def upcoming(self, n: int = 14) -> list[dict]:
        today = date.today()
        lo, hi = (today + timedelta(days=1)).isoformat(), (today + timedelta(days=400)).isoformat()
        idxs = [i for i in dict.fromkeys(self.lists.get("upcoming", []) + self.lists.get("trending", []))
                if self.release[i] and lo <= self.release[i] <= hi]
        idxs.sort(key=lambda i: -self.popularity[i])
        out = []
        for i in idxs[:n]:
            c = self.card(i)
            out.append({"id": str(c["id"]), "movieId": c["id"], "title": c["title"],
                        "release": f"{self.release[i]}T00:00:00+05:30", "headline": c["title"],
                        "tmdbId": int(self.movies.iloc[i]["tmdbId"]), "lang": c["lang"],
                        "backdrop": c["backdrop"], "poster": c["poster"]})
        return out

    def spotlight(self, n: int = 7) -> list[dict]:
        """Biggest films right now, one language at a time so the hero isn't all Hollywood."""
        pool = [i for i in dict.fromkeys(self.lists.get("now_playing", []) + self.lists.get("trending", [])
                                         + self.lists.get("recent", []))
                if self.released[i] and self.tmdb_votes[i] >= 3 and tmdb.lookup(self.tkey(i)).get("backdrop")]
        if not pool:
            return []
        by_lang: dict[str, list[int]] = {}
        for i in sorted(pool, key=lambda i: -self.popularity[i]):
            by_lang.setdefault(self.lang[i] or "en", []).append(i)
        order = ["en", "hi", "te", "kn", "ta", "ml"] + [k for k in by_lang if k not in ("en", "hi", "te", "kn", "ta", "ml")]
        picked = []
        while len(picked) < n and any(by_lang.values()):
            for k in order:
                if by_lang.get(k) and len(picked) < n:
                    picked.append(by_lang[k].pop(0))
        return self._cards(picked)

    # ------------------------------------------------------- recommendations
    def _vectors(self, ratings: dict[int, float]):
        pairs = [(self.cat.index[m], r) for m, r in ratings.items() if m in self.cat.index]
        idx = np.array([p[0] for p in pairs], dtype=int)
        vals = np.array([p[1] for p in pairs], dtype=float)
        return idx, vals

    def _profile_affinity(self, idx, vals) -> np.ndarray:
        """Cosine between each film's TF-IDF row and the user's taste profile (liked rows minus disliked).

        Used for cold-start items, which have no item-CF neighbours and whose content
        neighbours are mostly other new films.
        """
        X = self.m["content"].X
        w = np.clip(vals - 2.75, -1, None)
        prof = X[idx].T @ w
        prof = prof / (np.linalg.norm(prof) + 1e-9)
        return np.asarray(X @ prof).ravel()

    def _language_preference(self, idx, vals, picked) -> np.ndarray:
        """Per film: the share of the user's liked films in its language (0..1); languages the user
        picked sit a full point above the strongest inferred one; languages absent from a clear profile
        (3+ liked films, or any picked) get -0.5."""
        liked = idx[vals >= 3.5] if len(idx) else idx
        langs = [self.lang[i] for i in liked if self.lang[i]]
        pref = {c: langs.count(c) / len(liked) for c in set(langs)} if len(liked) else {}
        top = max(pref.values(), default=0.0)
        for c in picked or []:
            pref[c] = 1.0 + top                          # an explicit choice outweighs inferred taste
        out = np.zeros(self.cat.n_items)
        if len(liked) >= 3 or picked:
            out[self.lang != ""] = -0.5
        for c, w in pref.items():
            out[self.lang == c] = w
        return out

    def _calibrated_affinity(self, warm_aff: np.ndarray, cold_aff: np.ndarray) -> np.ndarray:
        """Put new films on the same scale as MovieLens films by quantile mapping.

        The two affinities come from different signals (neighbourhoods vs. profile cosine),
        so raw values aren't comparable. A new film at the 95th percentile of profile
        cosine gets the affinity of a MovieLens film at the 95th percentile.
        """
        warm, cold = ~self.cold & self.eligible, self.cold & self.eligible
        if not warm.any() or not cold.any():
            return warm_aff
        ref = np.sort(warm_aff[warm])
        q = _pct(cold_aff, cold)
        out = warm_aff.copy()
        out[cold] = np.interp(q[cold], np.linspace(0, 1, len(ref)), ref)
        return out

    def recommend(self, ratings: dict[int, float], n: int = 20, alpha: float | None = None,
                  genres: list[str] | None = None, exclude: set[int] | None = None,
                  model: str = "hybrid", genre: str | None = None, languages: list[str] | None = None,
                  lang: str | None = None, new_only: bool = False, kind: str | None = None) -> dict:
        a = a_set = self.alpha if alpha is None else float(np.clip(alpha, 0, 1))
        idx, vals = self._vectors(ratings)
        seen = set(idx.tolist()) | {self.cat.index[m] for m in (exclude or set()) if m in self.cat.index}
        lang_bonus = self._language_preference(idx, vals, languages)

        if len(idx) == 0:
            # cold start: popularity (both layers), nudged towards picked genres, languages and recent films
            score = self.pop_rank * (1 + 0.25 * self.is_new) * (1 + 0.6 * lang_bonus)
            if genres:
                g = set(genres)
                score = score * np.array([1 + 0.4 * len(g.intersection(gs)) for gs in self.genres_of])
            content = collab = None
            final = score
            mode = "cold_start"
        else:
            content = np.clip(self.m["content"].predict(idx, vals) + self.prior_bias, 0.5, 5)
            collab = np.clip(self.m[self.collab_name].predict(idx, vals) + self.prior_bias, 0.5, 5)
            if model == "content":
                final = content
            elif model in ("item_cf", "user_cf", "svd"):
                final = collab if model == self.collab_name else np.clip(
                    self.m[model].predict(idx, vals) + self.prior_bias, 0.5, 5)
            else:
                # Collaborative filtering only knows films with MovieLens ratings. When a user has rated
                # mostly new / Indian films it has nothing to go on and falls back to old crowd-pleasers,
                # so its weight shrinks with the share of the user's ratings it can actually see.
                # An α chosen on the slider is used exactly as given.
                coverage = float(np.mean(~self.cold[idx]))
                if alpha is None:
                    a = 1 - (1 - a) * coverage
                pred = a * content + (1 - a) * collab
                prof = self._profile_affinity(idx, vals)
                aff = neighbourhood_affinity(self.m["content"], self.m["item_cf"], idx, vals, a)
                aff = self._calibrated_affinity(aff, prof)
                if coverage < 1:
                    # Neighbourhoods are sparse around new films, so for users who rate them lean on the
                    # TF-IDF taste profile, which scores every film on the same scale.
                    pos = prof[prof > 0]
                    prof_n = np.clip(prof / (np.quantile(pos, 0.99) if len(pos) else 1), 0, 1)
                    aff = coverage * aff + (1 - coverage) * prof_n
                final = pred / 5 + AFFINITY_WEIGHT * aff
            if genres:  # tiny tie-breaker for declared tastes
                g = set(genres)
                final = final + np.array([0.04 * len(g.intersection(gs)) for gs in self.genres_of])
            final = final + lang_bonus * (LANG_BOOST if model == "hybrid" else 2 * LANG_BOOST)
            mode = model

        mask = np.ones(self.cat.n_items, bool)
        if seen:
            mask[list(seen)] = False
        mask = self._and(mask, self._genre_mask(genre), self.lang == lang if lang else None,
                         self.is_new if new_only else None)
        top = self._diverse(self._top(final, n * 4, mask=mask, pool=self.eligible_for(kind)), n)

        liked = idx[vals >= 3.5] if len(idx) else idx

        def extra(i):
            e = {}
            if content is not None:
                p = a * content[i] + (1 - a) * collab[i] if model == "hybrid" else final[i]
                e["predicted"] = round(float(np.clip(p, 0.5, 5)), 2)
                e["content_score"] = round(float(content[i]), 2)
                e["collab_score"] = round(float(collab[i]), 2)
                e["reason"] = self._reason(i, liked if len(liked) else idx, lang_bonus[i] > 0)
            elif languages and self.lang[i] in languages:
                e["reason"] = {"type": "popular", "text": f"Popular in {lang_name(self.lang[i])}"}
            else:
                e["reason"] = {"type": "popular", "text": "Popular with movie lovers"}
            return e

        return {
            "mode": mode,
            "alpha": a_set,
            "alpha_effective": round(a, 3),
            "alpha_tuned": self.alpha,
            "collaborative": self.collab_name,
            "n_ratings": int(len(idx)),
            "items": self._cards(top, extra),
        }

    def _diverse(self, ranked, n: int) -> list[int]:
        """Keep rank order but allow at most FRANCHISE_CAP films per series (no wall of Toy Story sequels)."""
        out, per = [], {}
        for i in ranked:
            k = self.franchise[i]
            if per.get(k, 0) < FRANCHISE_CAP:
                per[k] = per.get(k, 0) + 1
                out.append(int(i))
                if len(out) == n:
                    break
        return out

    def _reason(self, i: int, liked: np.ndarray, lang_match: bool = False) -> dict:
        c = self.m["content"].explain(i, liked)
        f = self.m["item_cf"].explain(i, liked)
        if f and (not c or f[1] * 1.2 >= c[1]):
            return {"type": "collaborative", "text": f"Fans of {self.titles[f[0]]} loved this",
                    "movieId": int(self.cat.movie_ids[f[0]])}
        if not c and len(liked):  # new films: closest liked title by TF-IDF cosine
            X = self.m["content"].X
            sims = (X[liked] @ X[i].T).toarray().ravel()
            if sims.max() > 0.3:
                c = (int(liked[int(np.argmax(sims))]), float(sims.max()))
            elif lang_match and lang_name(self.lang[i]):
                return {"type": "taste", "text": f"Top {lang_name(self.lang[i])} pick for your taste"}
        if c:
            return {"type": "content", "text": f"Because you liked {self.titles[c[0]]}",
                    "movieId": int(self.cat.movie_ids[c[0]])}
        gs = self.genres_of[i]
        return {"type": "taste", "text": f"Matches your taste in {gs[0]}" if gs else "Picked for you"}

    def onboarding_pool(self) -> list[dict]:
        """Well-known titles across genres and languages for the first-run picker."""
        picked, per_genre = [], {}
        score = np.log1p(self.count) * self.bayes
        for i in np.argsort(-score):
            if len(picked) >= 30:
                break
            g = self.genres_of[i][0] if self.genres_of[i] else "Other"
            if per_genre.get(g, 0) >= 5:
                continue
            per_genre[g] = per_genre.get(g, 0) + 1
            picked.append(int(i))
        for code in ("en",) + INDIAN:  # recent hits everyone has heard of
            mask = self.cold & self.eligible & (self.lang == code) & (self.tmdb_votes >= 40)
            picked += [int(i) for i in self._top(self.quality * np.log1p(self.tmdb_votes), 8, mask=mask)]
        return self._cards(list(dict.fromkeys(picked)))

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


__all__ = ["Engine", "FRESH_OFFSET", "INDIAN"]
