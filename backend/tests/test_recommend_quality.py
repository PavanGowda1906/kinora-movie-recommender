"""Taste profiles that must get on-point recommendations (guards the serving re-rank)."""


def _ids(engine, *queries):
    return [engine.search(q, 1)[0]["id"] for q in queries]


def _langs(engine, items):
    return [engine.lang[engine.cat.index[m["id"]]] for m in items]


def test_indian_profile_gets_indian_films(engine):
    ids = _ids(engine, "kgf chapter 1", "kantara", "rrr", "baahubali beginning", "salaar")
    out = engine.recommend({m: 5.0 for m in ids}, n=10)
    langs = _langs(engine, out["items"])
    assert sum(lang in ("kn", "te", "ta", "hi", "ml") for lang in langs) >= 8, langs
    assert out["alpha_effective"] == 1.0   # collaborative filtering has nothing to go on here


def test_malayalam_profile_stays_malayalam(engine):
    ids = _ids(engine, "premam", "manjummel boys", "kumbalangi nights")
    langs = _langs(engine, engine.recommend({m: 5.0 for m in ids}, n=10)["items"])
    assert langs.count("ml") >= 7, langs


def test_hollywood_profile_is_not_flooded_by_other_languages(engine):
    ids = _ids(engine, "interstellar", "inception", "the dark knight", "the prestige")
    out = engine.recommend({m: 5.0 for m in ids}, n=10)
    assert _langs(engine, out["items"]).count("en") >= 9
    assert out["alpha_effective"] == out["alpha"]   # all warm films: the trained α is used as is


def test_franchise_cap(engine):
    ids = _ids(engine, "toy story", "finding nemo", "inside out", "ratatouille", "up")
    items = engine.recommend({m: 5.0 for m in ids}, n=20)["items"]
    keys = [engine.franchise[engine.cat.index[m["id"]]] for m in items]
    assert max(keys.count(k) for k in set(keys)) <= 2, keys


def test_explicit_alpha_is_respected(engine):
    ids = _ids(engine, "kgf chapter 1", "kantara", "rrr")
    r = {m: 5.0 for m in ids}
    assert engine.recommend(r, n=5, alpha=0.2)["alpha_effective"] == 0.2
    a = [m["id"] for m in engine.recommend(r, n=10, alpha=0.0)["items"]]
    b = [m["id"] for m in engine.recommend(r, n=10, alpha=1.0)["items"]]
    assert a != b
