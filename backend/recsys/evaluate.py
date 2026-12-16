"""Offline evaluation: RMSE, MAE, Precision@K, Recall@K, F1@K."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .models import Catalog


def user_vectors(cat: Catalog, ratings: pd.DataFrame) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    out = {}
    idx_all = cat.to_idx(ratings)
    for (uid, grp_idx) in ratings.groupby("userId").indices.items():
        out[int(uid)] = (idx_all[grp_idx], ratings["rating"].to_numpy()[grp_idx].astype(np.float64))
    return out


def predict_all(models: dict, cat: Catalog, train: pd.DataFrame, test: pd.DataFrame,
                user_maps: dict[str, dict[int, int]]) -> dict[str, dict[int, np.ndarray]]:
    """Full prediction vector per (model, test user). Uses only the user's *training* ratings."""
    tr = user_vectors(cat, train)
    preds: dict[str, dict[int, np.ndarray]] = {m: {} for m in models}
    for uid in test["userId"].unique():
        idx, vals = tr.get(int(uid), (np.array([], int), np.array([])))
        for name, model in models.items():
            uidx = user_maps.get(name, {}).get(int(uid))
            preds[name][int(uid)] = model.predict(idx, vals, user_idx=uidx)
    return preds


def rating_metrics(pred_vecs: dict[int, np.ndarray], cat: Catalog, test: pd.DataFrame) -> dict:
    items = cat.to_idx(test)
    est = np.array([pred_vecs[int(u)][i] for u, i in zip(test["userId"], items)])
    err = est - test["rating"].to_numpy()
    return {"rmse": float(np.sqrt(np.mean(err ** 2))), "mae": float(np.mean(np.abs(err)))}


def topk_metrics(pred_vecs: dict[int, np.ndarray], cat: Catalog, train: pd.DataFrame,
                 test: pd.DataFrame, k: int = 10, threshold: float = 3.5,
                 relevant_threshold: float = 4.0, min_item_count: np.ndarray | None = None) -> dict:
    """Two standard protocols.

    * ``test_items`` (as in the Surprise FAQ): rank the user's held-out items by
      predicted rating; recommended = top-K with est >= threshold, relevant =
      true rating >= threshold.
    * ``catalog``: rank every movie the user has not rated in training;
      relevant = held-out movies rated >= relevant_threshold. Much harder,
      closer to what the app actually does.
    """
    test_items = cat.to_idx(test)
    train_idx = user_vectors(cat, train)
    p_a, r_a, p_b, r_b = [], [], [], []
    for uid, grp in test.groupby("userId").indices.items():
        uid = int(uid)
        vec = pred_vecs[uid]
        it = test_items[grp]
        true = test["rating"].to_numpy()[grp]

        # protocol A — held-out items only
        est = vec[it]
        order = np.argsort(-est)[:k]
        rec = order[est[order] >= threshold]
        rel = true >= threshold
        n_rel_rec = int(rel[rec].sum())
        p_a.append(n_rel_rec / len(rec) if len(rec) else 0.0)
        r_a.append(n_rel_rec / rel.sum() if rel.sum() else 0.0)

        # protocol B — whole catalogue
        relevant = set(it[true >= relevant_threshold].tolist())
        if not relevant:
            continue
        scores = vec.copy()
        seen = train_idx.get(uid, (np.array([], int), None))[0]
        scores[seen] = -np.inf
        if min_item_count is not None:
            scores[min_item_count < 1] = -np.inf  # never-rated items can't be relevant anyway
        top = np.argpartition(-scores, k)[:k]
        hits = len(relevant.intersection(top.tolist()))
        p_b.append(hits / k)
        r_b.append(hits / len(relevant))

    def f1(p, r):
        return 2 * p * r / (p + r) if p + r else 0.0

    pa, ra, pb, rb = map(lambda x: float(np.mean(x)) if x else 0.0, (p_a, r_a, p_b, r_b))
    return {
        "k": k,
        "test_items": {"precision": pa, "recall": ra, "f1": f1(pa, ra)},
        "catalog": {"precision": pb, "recall": rb, "f1": f1(pb, rb)},
    }
