"""Training / evaluation pipeline shared by the CLI script, tests and notebook."""
from __future__ import annotations

import json
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import data as D
from .evaluate import predict_all, rating_metrics, topk_metrics, user_vectors
from .models import SVD, Baseline, Catalog, ContentKNN, ItemKNN, UserKNN, neighbourhood_affinity, ranked_hybrid

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "artifacts"
COLLAB_CHOICES = ("item_cf", "user_cf", "svd")


def fit_models(cat: Catalog, movies: pd.DataFrame, ratings: pd.DataFrame, log=print) -> dict:
    t = time.time()
    base = Baseline().fit(cat, ratings)
    content = ContentKNN().fit(cat, ratings, movies, base)
    log(f"  content-based (TF-IDF + cosine) ready  {time.time() - t:5.1f}s")
    item = ItemKNN().fit(cat, ratings, base)
    log(f"  item-based CF ready                     {time.time() - t:5.1f}s")
    user = UserKNN().fit(cat, ratings, base)
    log(f"  user-based CF ready                     {time.time() - t:5.1f}s")
    svd = SVD().fit(cat, ratings)
    log(f"  SVD matrix factorisation ready          {time.time() - t:5.1f}s")
    return {"baseline": base, "content": content, "item_cf": item, "user_cf": user, "svd": svd}


def _user_maps(models: dict) -> dict:
    return {"user_cf": models["user_cf"].user_index, "svd": models["svd"].user_index}


def _rmse(a: dict, b: dict, alpha: float, cat, test) -> float:
    mixed = {u: alpha * a[u] + (1 - alpha) * b[u] for u in a}
    return rating_metrics(mixed, cat, test)["rmse"]


def tune(cat, movies, train, log=print) -> dict:
    """Pick the collaborative component and alpha on a validation slice of train."""
    tr, val = D.train_test_split(train, test_frac=0.1, seed=7)
    log(f"Tuning on {len(tr):,} ratings, validating on {len(val):,}")
    models = fit_models(cat, movies, tr, log)
    preds = predict_all({k: models[k] for k in ("content",) + COLLAB_CHOICES}, cat, tr, val, _user_maps(models))
    alphas = [round(a, 2) for a in np.linspace(0, 1, 21)]
    curves = {c: [_rmse(preds["content"], preds[c], a, cat, val) for a in alphas] for c in COLLAB_CHOICES}
    best_c, best_i = min(((c, int(np.argmin(v))) for c, v in curves.items()), key=lambda x: curves[x[0]][x[1]])
    log(f"Best: collaborative={best_c}, alpha={alphas[best_i]}, val RMSE={curves[best_c][best_i]:.4f}")
    return {"collaborative": best_c, "alpha": alphas[best_i], "alphas": alphas, "curves": curves}


def evaluate(cat, movies, train, test, tuned, k: int = 10, log=print) -> dict:
    log(f"Evaluating: train {len(train):,} / test {len(test):,} ratings")
    models = fit_models(cat, movies, train, log)
    names = ("baseline", "content", "item_cf", "user_cf", "svd")
    preds = predict_all({n: models[n] for n in names}, cat, train, test, _user_maps(models))
    a = tuned["alpha"]
    preds["hybrid"] = {u: a * preds["content"][u] + (1 - a) * preds[tuned["collaborative"]][u]
                       for u in preds["content"]}
    # the ranking the app actually serves: hybrid prediction re-ranked by neighbourhood affinity
    tr = user_vectors(cat, train)
    ranked = {}
    for u in preds["hybrid"]:
        idx, vals = tr.get(u, (np.array([], int), np.array([])))
        aff = neighbourhood_affinity(models["content"], models["item_cf"], idx, vals, a)
        ranked[u] = ranked_hybrid(preds["hybrid"][u], aff)
    counts = models["baseline"].item_counts
    results = {}
    for name, vecs in preds.items():
        m = rating_metrics(vecs, cat, test)
        m.update(topk_metrics(vecs, cat, train, test, k=k, min_item_count=counts))
        results[name] = m
        log(f"  {name:9s} RMSE {m['rmse']:.4f}  MAE {m['mae']:.4f}  "
            f"P@{k} {m['test_items']['precision']:.3f}  R@{k} {m['test_items']['recall']:.3f}  "
            f"catalog P@{k} {m['catalog']['precision']:.3f}")
    m = topk_metrics(ranked, cat, train, test, k=k, min_item_count=counts)
    results["hybrid_ranked"] = {"rmse": None, "mae": None, "k": k, "test_items": None, "catalog": m["catalog"]}
    log(f"  hybrid+rerank (served)  catalog P@{k} {m['catalog']['precision']:.3f}  R@{k} {m['catalog']['recall']:.3f}")
    return results


def run(log=print, out_dir: Path = ARTIFACT_DIR) -> dict:
    t0 = time.time()
    ds = D.load()
    cat = Catalog(ds.movies)
    train, test = D.train_test_split(ds.ratings)
    tuned = tune(cat, ds.movies, train, log)
    results = evaluate(cat, ds.movies, train, test, tuned, log=log)

    # Metrics above use the MovieLens catalogue only. The served models also cover the
    # TMDB snapshot (recent + Indian films): cold-start items placed by content alone.
    fresh = D.load_fresh() or {}
    full = D.with_fresh(ds.movies, fresh or None)
    cat = Catalog(full)
    log(f"Fitting production models on all ratings ({len(full) - len(ds.movies):,} TMDB films added)")
    final = fit_models(cat, full, ds.ratings, log)
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "movies": full,
        "lists": fresh.get("lists", {}),
        "fetched": fresh.get("fetched"),
        "ratings": ds.ratings,
        "catalog": cat,
        "models": final,
        "collaborative": tuned["collaborative"],
        "alpha": tuned["alpha"],
    }
    bundle_tmp = out_dir / "bundle.pkl.tmp"
    with open(bundle_tmp, "wb") as f:
        pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)

    metrics = {
        "dataset": {
            "name": "MovieLens latest-small",
            "movies": int(len(ds.movies)),
            "users": int(ds.ratings["userId"].nunique()),
            "ratings": int(len(ds.ratings)),
            "sparsity": float(1 - len(ds.ratings) / (len(ds.movies) * ds.ratings["userId"].nunique())),
            "train": int(len(train)),
            "test": int(len(test)),
        },
        "tuning": tuned,
        "results": results,
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "train_seconds": round(time.time() - t0, 1),
    }
    with open(out_dir / "metrics.json.tmp", "w") as f:
        json.dump(metrics, f, indent=2)
    (out_dir / "metrics.json.tmp").replace(out_dir / "metrics.json")
    bundle_tmp.replace(out_dir / "bundle.pkl")  # last, so a watching server reloads a complete set
    log(f"Done in {time.time() - t0:.0f}s → {out_dir}")
    return metrics
