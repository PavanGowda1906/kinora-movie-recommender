"""Unit tests for the recommendation models on the real MovieLens data."""
import numpy as np
import pytest

from recsys import data as D
from recsys.evaluate import rating_metrics, topk_metrics
from recsys.models import SVD, Baseline, Catalog, ContentKNN, ItemKNN, UserKNN


@pytest.fixture(scope="module")
def setup():
    ds = D.load()
    cat = Catalog(ds.movies)
    train, test = D.train_test_split(ds.ratings)
    base = Baseline().fit(cat, train)
    return ds, cat, train, test, base


def test_split_is_disjoint_and_keeps_every_user(setup):
    ds, _, train, test, _ = setup
    assert set(train.index).isdisjoint(test.index)
    assert len(train) + len(test) == len(ds.ratings)
    assert set(train.userId) == set(ds.ratings.userId)


def test_title_cleaning(setup):
    ds = setup[0]
    row = ds.movies[ds.movies.movieId == 2571].iloc[0]
    assert row.clean_title == "The Matrix" and row.year == 1999
    assert "Sci-Fi" in row.genres


def test_content_similarity_is_cosine_of_tfidf(setup):
    ds, cat, train, _, base = setup
    m = ContentKNN().fit(cat, train, ds.movies, base)
    toy, toy2 = cat.index[1], cat.index[3114]  # Toy Story, Toy Story 2
    assert toy2 in [j for j, _ in m.similar(toy, 40)]
    # similarity is a cosine: bounded and self-excluded
    assert m.S.max() <= 1.0 + 1e-6 and m.S[toy, toy] == 0


@pytest.mark.parametrize("cls", [ItemKNN, UserKNN])
def test_collaborative_predictions_on_rating_scale(setup, cls):
    _, cat, train, _, base = setup
    m = cls().fit(cat, train, base)
    idx = np.array([cat.index[1], cat.index[2571]])
    p = m.predict(idx, np.array([5.0, 4.5]))
    assert p.shape == (cat.n_items,) and p.min() >= 0.5 and p.max() <= 5.0


def test_svd_fold_in_matches_trained_user(setup):
    _, cat, train, _, _ = setup
    svd = SVD(n_epochs=8).fit(cat, train)
    uid = int(train.userId.iloc[0])
    rows = train[train.userId == uid]
    idx, vals = cat.to_idx(rows), rows.rating.to_numpy(float)
    trained = svd.predict(idx, vals, user_idx=svd.user_index[uid])
    folded = svd.predict(idx, vals)
    assert np.corrcoef(trained, folded)[0, 1] > 0.7


def test_cold_start_user_gets_baseline(setup):
    _, cat, _, _, base = setup
    p = base.predict(np.array([], int), np.array([]))
    assert np.allclose(p, np.clip(base.mu + base.b_i, 0.5, 5))


def test_metrics_math():
    import pandas as pd

    class Cat:
        index = {10: 0, 20: 1, 30: 2}
        def to_idx(self, df):
            return df.movieId.map(self.index).to_numpy()

    test = pd.DataFrame({"userId": [1, 1, 1], "movieId": [10, 20, 30], "rating": [5.0, 4.0, 1.0]})
    train = pd.DataFrame({"userId": [1], "movieId": [10], "rating": [5.0]}).iloc[:0]
    preds = {1: np.array([4.0, 4.0, 2.0])}
    m = rating_metrics(preds, Cat(), test)
    assert m["mae"] == pytest.approx((1 + 0 + 1) / 3)
    assert m["rmse"] == pytest.approx(np.sqrt(2 / 3))
    t = topk_metrics(preds, Cat(), train, test, k=2)
    assert t["test_items"]["precision"] == 1.0 and t["test_items"]["recall"] == 1.0
