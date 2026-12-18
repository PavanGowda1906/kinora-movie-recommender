"""Series live beside films without leaking into film lists or borrowing a film's TMDB data."""


def test_film_lists_stay_films(engine):
    items = (engine.trending(40) + engine.new_releases(40) + engine.by_language("hi", 40) + engine.popular(40)
             + engine.browse(n=200) + engine.browse(n=100, genre="Drama", sort="newest"))
    assert items and all(m["kind"] == "movie" for m in items)


def test_series_browse_rail_and_detail(client, engine):
    shows = client.get("/api/browse?kind=tv&n=24").get_json()["items"]
    assert len(shows) == 24 and all(m["kind"] == "tv" for m in shows)
    rail = client.get("/api/home").get_json()["series"]
    assert rail and all(m["kind"] == "tv" for m in rail)
    d = client.get(f"/api/movies/{shows[0]['id']}").get_json()
    assert d["kind"] == "tv" and d["tmdbId"] is None and "/tv/" in d["tmdb_url"]
    assert all(m["kind"] == "tv" for m in d["similar"])          # series suggest series
    i = engine.cat.index[shows[0]["id"]]
    assert engine.tkey(i).startswith("tv")                        # never a film's poster/cast cache key


def test_series_recommendations(engine):
    ids = [engine.search(q, 1)[0]["id"] for q in ("breaking bad", "dark", "stranger things")]
    items = engine.recommend({m: 5.0 for m in ids}, n=10, kind="tv")["items"]
    assert len(items) == 10 and all(m["kind"] == "tv" for m in items)
    films = engine.recommend({m: 5.0 for m in ids}, n=10)["items"]
    assert all(m["kind"] == "movie" for m in films)


def test_tv_cache_keys():
    from app import tmdb
    assert tmdb._key("tv1396") == "tv1396" and tmdb._key(1396) == "1396" and tmdb._key("tvx") is None
    assert tmdb._path("tv1396") == "/tv/1396" and tmdb._path("1396") == "/movie/1396"
