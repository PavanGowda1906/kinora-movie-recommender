"""Recommendation models.

Every model predicts on the 0.5–5 rating scale for *all* items, given only the
ratings of one user (``{item_index: rating}``). That means a brand-new app
user can be scored instantly, without retraining, and that the hybrid
``alpha * content + (1 - alpha) * collaborative`` is a blend of two numbers in
the same units.

Models
------
* ``Baseline``          mu + b_u + b_i  (regularised biases, fallback for all others)
* ``ContentKNN``        TF-IDF on genres + tags + decade, cosine similarity
* ``ItemKNN``           item-based collaborative filtering (Sarwar et al. 2001)
* ``UserKNN``           user-based collaborative filtering
* ``SVD``               biased matrix factorisation trained with SGD (Koren et al. 2009),
                        new users are "folded in" with a closed-form ridge solve
* ``Hybrid``            weighted hybrid (Burke 2002)
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

RATING_MIN, RATING_MAX = 0.5, 5.0


def _clip(x: np.ndarray) -> np.ndarray:
    return np.clip(x, RATING_MIN, RATING_MAX)


class Catalog:
    """Maps between MovieLens ids and dense indices; shared by all models."""

    def __init__(self, movies: pd.DataFrame):
        self.movie_ids = movies["movieId"].to_numpy()
        self.index = {int(m): i for i, m in enumerate(self.movie_ids)}
        self.n_items = len(self.movie_ids)

    def to_idx(self, ratings: pd.DataFrame) -> np.ndarray:
        return ratings["movieId"].map(self.index).to_numpy()


class Baseline:
    """mu + b_u + b_i with damped means (Koren 2010, 'baseline predictors')."""

    name = "baseline"

    def __init__(self, item_reg: float = 25.0, user_reg: float = 10.0):
        self.item_reg, self.user_reg = item_reg, user_reg

    def fit(self, cat: Catalog, ratings: pd.DataFrame) -> "Baseline":
        items = cat.to_idx(ratings)
        r = ratings["rating"].to_numpy(dtype=np.float64)
        self.mu = float(r.mean())
        sums = np.bincount(items, weights=r - self.mu, minlength=cat.n_items)
        counts = np.bincount(items, minlength=cat.n_items)
        self.b_i = sums / (counts + self.item_reg)
        self.item_counts = counts
        return self

    def user_bias(self, idx: np.ndarray, vals: np.ndarray) -> float:
        if len(idx) == 0:
            return 0.0
        return float(np.sum(vals - self.mu - self.b_i[idx]) / (len(idx) + self.user_reg))

    def base_vector(self, idx: np.ndarray, vals: np.ndarray) -> np.ndarray:
        return self.mu + self.user_bias(idx, vals) + self.b_i

    def predict(self, idx, vals, user_idx=None) -> np.ndarray:
        return _clip(self.base_vector(idx, vals))


def _topk_sparse(dense: np.ndarray, k: int, row_offset: int) -> sp.csr_matrix:
    """Keep the k largest positive entries per row of a dense similarity block."""
    n_rows, n_cols = dense.shape
    for r in range(n_rows):                     # no self-similarity
        if row_offset + r < n_cols:
            dense[r, row_offset + r] = 0.0
    dense[dense < 0] = 0.0
    k = min(k, n_cols)
    part = np.argpartition(-dense, k - 1, axis=1)[:, :k]
    vals = np.take_along_axis(dense, part, axis=1)
    rows = np.repeat(np.arange(n_rows), k)
    m = sp.csr_matrix((vals.ravel(), (rows, part.ravel())), shape=(n_rows, n_cols))
    m.eliminate_zeros()
    return m


class _NeighbourhoodItemModel:
    """Shared prediction for item–item models (content or collaborative).

    pred(u, i) = b_ui + sum_j s_ij (r_uj - b_uj) / (lambda + sum_j |s_ij|)
    where j runs over the k nearest neighbours of i that the user has rated.
    The shrinkage term lambda pulls weakly supported predictions to the baseline.
    """

    def __init__(self, k: int = 40, shrink: float = 1.0):
        self.k, self.shrink = k, shrink

    def _build(self, block_fn, n: int, chunk: int = 1024) -> None:
        blocks = [_topk_sparse(block_fn(s, min(s + chunk, n)), self.k, s) for s in range(0, n, chunk)]
        self.S = sp.vstack(blocks).tocsr().astype(np.float32)

    def predict(self, idx, vals, user_idx=None) -> np.ndarray:
        base = self.baseline.base_vector(idx, vals)
        if len(idx) == 0:
            return _clip(base)
        dev = np.zeros(self.S.shape[1])
        ind = np.zeros(self.S.shape[1])
        dev[idx] = vals - base[idx]
        ind[idx] = 1.0
        num = self.S @ dev
        den = self.S @ ind
        return _clip(base + num / (den + self.shrink))

    def explain(self, item: int, idx: np.ndarray) -> tuple[int, float] | None:
        """Which of the user's rated items contributed most to this item's score."""
        row = self.S.getrow(item)
        if row.nnz == 0 or len(idx) == 0:
            return None
        mask = np.isin(row.indices, idx)
        if not mask.any():
            return None
        j = int(np.argmax(np.where(mask, row.data, -1)))
        return int(row.indices[j]), float(row.data[j])

    def similar(self, item: int, n: int = 12) -> list[tuple[int, float]]:
        row = self.S.getrow(item)
        order = np.argsort(-row.data)[:n]
        return [(int(row.indices[o]), float(row.data[o])) for o in order]


class ContentKNN(_NeighbourhoodItemModel):
    """Content-based filtering: TF-IDF + cosine similarity over movie metadata.

    Three TF-IDF spaces are built and each row is L2-normalised per space:
    genres, descriptive text (user tags + title words, which also links
    franchises such as "Toy Story" 1-3) and release decade. Stacking the
    blocks scaled by sqrt(weight) makes the dot product a weighted sum of
    the three cosine similarities. Without this split, the 84% of movies that
    have no tags would match purely on genre and drown out tagged titles.
    """

    name = "content"
    WEIGHTS = {"genre": 0.55, "text": 0.35, "decade": 0.10}
    STOP = {"the", "a", "an", "of", "and", "in", "on", "to", "for", "with", "la", "le", "les", "de", "el", "ii", "iii", "part"}

    @classmethod
    def fields(cls, movies: pd.DataFrame) -> dict[str, list[str]]:
        genre, text, decade = [], [], []
        for title, g, t, y in zip(movies["clean_title"], movies["genres"], movies["tags"], movies["year"]):
            genre.append(" ".join(x.lower().replace("-", "_").replace(" ", "_") for x in g))
            words = [w for w in re.findall(r"[a-z0-9]+", str(title).lower()) if w not in cls.STOP and len(w) > 1]
            text.append(" ".join([f"t_{w}" for w in words] + [x.replace(" ", "_") for x in t]))
            decade.append(f"d{int(y) // 10 * 10}" if pd.notna(y) else "")
        return {"genre": genre, "text": text, "decade": decade}

    def fit(self, cat: Catalog, ratings: pd.DataFrame, movies: pd.DataFrame,
            baseline: Baseline) -> "ContentKNN":
        self.baseline = baseline
        self.vectorizers, blocks = {}, []
        for name, docs in self.fields(movies).items():
            vec = TfidfVectorizer(token_pattern=r"[^ ]+", sublinear_tf=True)
            blocks.append(np.sqrt(self.WEIGHTS[name]) * normalize(vec.fit_transform(docs)))
            self.vectorizers[name] = vec
        X = sp.hstack(blocks).tocsr()
        self.X = X
        self._build(lambda a, b: (X[a:b] @ X.T).toarray(), cat.n_items)
        return self


def _residual_matrix(cat: Catalog, ratings: pd.DataFrame, baseline: Baseline):
    """Sparse users x items matrix of r_ui - b_ui, plus the user index map."""
    users = ratings["userId"].to_numpy()
    uniq, u_idx = np.unique(users, return_inverse=True)
    items = cat.to_idx(ratings)
    r = ratings["rating"].to_numpy(dtype=np.float64)
    b_u = np.zeros(len(uniq))
    np.add.at(b_u, u_idx, r - baseline.mu - baseline.b_i[items])
    b_u /= np.bincount(u_idx) + baseline.user_reg
    res = r - (baseline.mu + b_u[u_idx] + baseline.b_i[items])
    R = sp.csr_matrix((res, (u_idx, items)), shape=(len(uniq), cat.n_items))
    B = sp.csr_matrix((np.ones_like(res), (u_idx, items)), shape=R.shape)
    return R, B, {int(u): i for i, u in enumerate(uniq)}


class ItemKNN(_NeighbourhoodItemModel):
    """Item-based CF: cosine on baseline residuals with significance shrinkage."""

    name = "item_cf"

    def __init__(self, k: int = 40, shrink: float = 1.0, support_shrink: float = 10.0):
        super().__init__(k, shrink)
        self.support_shrink = support_shrink

    def fit(self, cat: Catalog, ratings: pd.DataFrame, baseline: Baseline) -> "ItemKNN":
        self.baseline = baseline
        R, B, _ = _residual_matrix(cat, ratings, baseline)
        Rt, Bt = R.T.tocsr(), B.T.tocsr()
        norms = np.sqrt(np.asarray(R.multiply(R).sum(axis=0)).ravel()) + 1e-9
        ss = self.support_shrink

        def block(a, b):
            num = (Rt[a:b] @ R).toarray()
            co = (Bt[a:b] @ B).toarray()
            sim = num / np.outer(norms[a:b], norms)
            return sim * (co / (co + ss))

        self._build(block, cat.n_items)
        return self


class UserKNN:
    """User-based CF: find the k most similar training users at request time."""

    name = "user_cf"

    def __init__(self, k: int = 40, shrink: float = 1.0, support_shrink: float = 10.0):
        self.k, self.shrink, self.support_shrink = k, shrink, support_shrink

    def fit(self, cat: Catalog, ratings: pd.DataFrame, baseline: Baseline) -> "UserKNN":
        self.baseline = baseline
        self.R, self.B, self.user_index = _residual_matrix(cat, ratings, baseline)
        self.norms = np.sqrt(np.asarray(self.R.multiply(self.R).sum(axis=1)).ravel()) + 1e-9
        return self

    def predict(self, idx, vals, user_idx=None) -> np.ndarray:
        base = self.baseline.base_vector(idx, vals)
        if len(idx) == 0:
            return _clip(base)
        res = np.zeros(self.R.shape[1])
        res[idx] = vals - base[idx]
        ind = np.zeros(self.R.shape[1])
        ind[idx] = 1.0
        sims = (self.R @ res) / (self.norms * (np.linalg.norm(res) + 1e-9))
        co = self.B @ ind
        sims *= co / (co + self.support_shrink)
        if user_idx is not None:
            sims[user_idx] = 0.0
        sims[sims < 0] = 0.0
        k = min(self.k, len(sims))
        top = np.argpartition(-sims, k - 1)[:k]
        w = sims[top]
        num = w @ self.R[top]
        den = w @ self.B[top]
        return _clip(base + np.asarray(num).ravel() / (np.asarray(den).ravel() + self.shrink))


class SVD:
    """Biased matrix factorisation (Funk/Koren SVD) trained with SGD.

    Same algorithm as ``surprise.SVD`` (hyperparameters tuned for this data);
    implemented in NumPy so the project has no compiled dependency. Users unseen at training time are
    folded in by solving a small ridge regression against the item factors.
    """

    name = "svd"

    def __init__(self, n_factors: int = 50, n_epochs: int = 25, lr: float = 0.007,
                 reg: float = 0.05, seed: int = 0):
        self.n_factors, self.n_epochs, self.lr, self.reg, self.seed = n_factors, n_epochs, lr, reg, seed

    def fit(self, cat: Catalog, ratings: pd.DataFrame) -> "SVD":
        rng = np.random.default_rng(self.seed)
        users = ratings["userId"].to_numpy()
        uniq, u = np.unique(users, return_inverse=True)
        self.user_index = {int(x): i for i, x in enumerate(uniq)}
        i = cat.to_idx(ratings)
        r = ratings["rating"].to_numpy(dtype=np.float64)
        n_u, n_i, k = len(uniq), cat.n_items, self.n_factors
        self.mu = float(r.mean())
        bu, bi = np.zeros(n_u), np.zeros(n_i)
        P = rng.normal(0, 0.1, (n_u, k))
        Q = rng.normal(0, 0.1, (n_i, k))
        lr, reg = self.lr, self.reg
        order = np.arange(len(r))
        for _ in range(self.n_epochs):
            rng.shuffle(order)
            for t in order:
                uu, ii = u[t], i[t]
                pu, qi = P[uu], Q[ii]
                err = r[t] - (self.mu + bu[uu] + bi[ii] + pu @ qi)
                bu[uu] += lr * (err - reg * bu[uu])
                bi[ii] += lr * (err - reg * bi[ii])
                P[uu] = pu + lr * (err * qi - reg * pu)
                Q[ii] = qi + lr * (err * pu - reg * qi)
        Q[np.bincount(i, minlength=n_i) == 0] = 0.0   # unrated items keep no random factors
        self.bu, self.bi, self.P, self.Q = bu, bi, P, Q
        return self

    def fold_in(self, idx: np.ndarray, vals: np.ndarray, lam: float = 2.0) -> tuple[float, np.ndarray]:
        """Closed-form user bias + factors for a new user (ridge regression)."""
        if len(idx) == 0:
            return 0.0, np.zeros(self.n_factors)
        X = np.hstack([np.ones((len(idx), 1)), self.Q[idx]])
        y = vals - self.mu - self.bi[idx]
        reg = lam * np.eye(X.shape[1])
        reg[0, 0] = lam * 2
        w = np.linalg.solve(X.T @ X + reg, X.T @ y)
        return float(w[0]), w[1:]

    def predict(self, idx, vals, user_idx=None) -> np.ndarray:
        if user_idx is not None:
            bu, pu = self.bu[user_idx], self.P[user_idx]
        else:
            bu, pu = self.fold_in(idx, vals)
        return _clip(self.mu + bu + self.bi + self.Q @ pu)


class Hybrid:
    """Weighted hybrid (Burke 2002): alpha * content + (1 - alpha) * collaborative.

    Both inputs are rating-scale predictions, so the blend is a rating too.
    The pipeline and the serving engine apply this formula on cached vectors.
    """

    name = "hybrid"

    def __init__(self, content, collaborative, alpha: float = 0.45):
        self.content, self.collaborative, self.alpha = content, collaborative, alpha

    def predict(self, idx, vals, user_idx=None, alpha: float | None = None) -> np.ndarray:
        a = self.alpha if alpha is None else alpha
        return a * self.content.predict(idx, vals) + (1 - a) * self.collaborative.predict(idx, vals, user_idx=user_idx)


def neighbourhood_affinity(content: "ContentKNN", item_cf: "ItemKNN", idx: np.ndarray, vals: np.ndarray,
                           alpha: float) -> np.ndarray:
    """Top-N item-based scoring (Deshpande & Karypis 2004), blended with the hybrid's alpha.

    Sums each movie's similarity to the movies the user liked (ratings below
    ~3 count against). Used to re-rank hybrid predictions for top-N lists.
    """
    like = np.zeros(content.S.shape[0])
    like[idx] = np.clip(vals - 2.75, -1, None)
    ac, af = content.S @ like, item_cf.S @ like
    norm = lambda x: x / (np.abs(x).max() + 1e-9)  # noqa: E731
    return alpha * norm(ac) + (1 - alpha) * norm(af)


AFFINITY_WEIGHT = 0.75


def ranked_hybrid(pred: np.ndarray, affinity: np.ndarray) -> np.ndarray:
    """Ranking score served by the app: predicted rating (scaled 0-1) + affinity."""
    return pred / 5 + AFFINITY_WEIGHT * affinity
