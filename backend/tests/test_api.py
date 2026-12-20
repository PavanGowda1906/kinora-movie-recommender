"""API tests run as fresh guest users against the trained artifacts."""
import uuid


def H():
    return {"X-Guest-Id": str(uuid.uuid4())}


def test_health(client):
    r = client.get("/api/health").get_json()
    assert r["ok"] and r["movies"] > 9000


def test_public_endpoints(client):
    for path in ["/api/home", "/api/genres", "/api/upcoming", "/api/metrics", "/api/onboarding",
                 "/api/lists/top_rated?n=5", "/api/lists/popular?genre=Comedy", "/api/search?q=toy story"]:
        assert client.get(path).status_code == 200, path
    spot = [m["id"] for m in client.get("/api/home").get_json()["spotlight"]]
    assert len(spot) == len(set(spot)) == 7
    assert client.get("/api/lists/nope").status_code == 404
    assert client.get("/api/movies/999999999").status_code == 404


def test_movie_detail(client):
    d = client.get("/api/movies/1").get_json()
    assert d["title"] == "Toy Story" and d["similar"] and d["also_liked"]
    assert sum(d["distribution"]) == d["votes"]


def test_auth_required(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"X-Guest-Id": "not-a-uuid"}).status_code == 401


def test_cold_start_then_personalised(client):
    h = H()
    cold = client.get("/api/recommendations", headers=h).get_json()
    assert cold["mode"] == "cold_start" and len(cold["items"]) > 0
    for mid in (1, 3114, 2355, 4886, 6377):  # Pixar films
        assert client.put(f"/api/ratings/{mid}", json={"rating": 5}, headers=h).status_code == 200
    rec = client.get("/api/recommendations?n=10", headers=h).get_json()
    assert rec["mode"] == "hybrid" and rec["n_ratings"] == 5
    ids = [m["id"] for m in rec["items"]]
    assert not set(ids) & {1, 3114, 2355, 4886, 6377}            # never recommend what you rated
    assert sum("Animation" in m["genres"] for m in rec["items"]) >= 4  # taste is reflected
    assert all("reason" in m and 0.5 <= m["predicted"] <= 5 for m in rec["items"])
    for model in ("content", "item_cf", "user_cf", "svd"):
        assert client.get(f"/api/recommendations?model={model}", headers=h).status_code == 200
    # alpha is a real knob
    a0 = client.get("/api/recommendations?alpha=0&n=10", headers=h).get_json()["items"]
    a1 = client.get("/api/recommendations?alpha=1&n=10", headers=h).get_json()["items"]
    assert [m["id"] for m in a0] != [m["id"] for m in a1]


def test_rating_validation_and_review(client):
    h = H()
    assert client.put("/api/ratings/1", json={"rating": 9}, headers=h).status_code == 400
    assert client.put("/api/ratings/1", json={"rating": "x"}, headers=h).status_code == 400
    assert client.put("/api/ratings/999999999", json={"rating": 3}, headers=h).status_code == 404
    client.put("/api/ratings/1", json={"rating": 4, "review": "  Great fun  "}, headers=h)
    d = client.get("/api/movies/1", headers=h).get_json()
    assert d["my_rating"] == {"rating": 4.0, "review": "Great fun"}
    assert any(r["review"] == "Great fun" for r in d["reviews"])
    client.delete("/api/ratings/1", headers=h)
    assert client.get("/api/me", headers=h).get_json()["stats"]["ratings"] == 0


def test_watchlist_and_profile(client):
    h = H()
    client.put("/api/watchlist/260", headers=h)
    client.put("/api/watchlist/260", headers=h)  # idempotent
    assert [m["id"] for m in client.get("/api/watchlist", headers=h).get_json()["items"]] == [260]
    me = client.patch("/api/me", json={"genres": ["Sci-Fi", "Bogus"], "onboarded": True}, headers=h).get_json()
    assert me["user"]["genres"] == ["Sci-Fi"] and me["user"]["onboarded"]
    client.delete("/api/watchlist/260", headers=h)
    assert client.get("/api/watchlist", headers=h).get_json()["items"] == []


def test_fresh_and_indian_catalogue(client):
    home = client.get("/api/home").get_json()
    years = [m["year"] for m in home["trending"] if m["year"]]
    assert years and min(years) >= 2018                       # "Talk of the town" is current
    langs = {l["code"]: l["items"] for l in home["languages"]}
    assert {"hi", "kn", "te", "ta", "ml"} <= set(langs) and all(len(v) >= 10 for v in langs.values())
    assert all(m["lang"] == "kn" for m in langs["kn"])
    assert client.get("/api/lists/lang_te?n=5").status_code == 200
    assert client.get("/api/lists/lang_xx").status_code == 404
    assert [m["title"] for m in client.get("/api/search?q=kgf").get_json()["items"]][:2] == ["K.G.F: Chapter 1", "K.G.F: Chapter 2"]
    assert "Bāhubali 2: The Conclusion" in [m["title"] for m in client.get("/api/search?q=baahubali").get_json()["items"]]
    up = client.get("/api/upcoming").get_json()["items"]
    assert up and all("movieId" in u for u in up)
    d = client.get(f"/api/movies/{langs['kn'][0]['id']}").get_json()
    assert d["language"] == "Kannada" and d["poster"] and d["similar"]


def test_new_films_reach_recommendations(client):
    h = H()
    for mid in (260, 1196, 2571, 1210, 589):                  # old English sci-fi only
        client.put(f"/api/ratings/{mid}", json={"rating": 5}, headers=h)
    items = client.get("/api/recommendations?n=20", headers=h).get_json()["items"]
    assert 3 <= sum(m["source"] == "tmdb" for m in items) <= 17  # both layers compete
    client.patch("/api/me", json={"languages": ["kn"]}, headers=h)
    items = client.get("/api/recommendations?n=20", headers=h).get_json()["items"]
    assert sum(m["lang"] == "kn" for m in items) >= 2         # a picked language shows up
    only = client.get("/api/recommendations?n=10&lang=te", headers=h).get_json()["items"]
    assert only and all(m["lang"] == "te" for m in only)
    new = client.get("/api/recommendations?n=10&new=1", headers=h).get_json()["items"]
    assert new and all(m["year"] >= 2023 for m in new)


def test_movie_extras_shape(client, monkeypatch):
    from app import tmdb
    sample = {
        "original_language": "kn",
        "credits": {"cast": [{"name": "A", "character": "Hero", "profile_path": "/a.jpg", "order": 0}],
                    "crew": [{"name": "D", "job": "Director"}, {"name": "M", "job": "Original Music Composer"}]},
        "videos": {"results": [{"site": "YouTube", "key": "en1", "type": "Trailer", "iso_639_1": "en", "official": True},
                               {"site": "YouTube", "key": "kn1", "type": "Trailer", "iso_639_1": "kn", "official": True},
                               {"site": "Vimeo", "key": "x", "type": "Trailer"}]},
        "watch/providers": {"results": {"IN": {"link": "L", "flatrate": [
            {"provider_name": "P", "logo_path": "/p.png", "display_priority": 1},
            {"provider_name": "P with Ads", "logo_path": "/q.png", "display_priority": 2}]}}},
    }
    x = tmdb._shape_extras(sample)
    assert x["trailer"]["key"] == "kn1"  # original-language trailer first
    assert [(c["name"], c["job"]) for c in x["crew"]] == [("D", "Director"), ("M", "Music")]
    assert [p["name"] for p in x["providers"]["stream"]] == ["P"]
    assert x["cast"][0]["photo"].endswith("/w185/a.jpg")

    monkeypatch.setattr(tmdb, "extras", lambda tid: None)  # offline: empty but well-formed
    r = client.get("/api/movies/1/extras")
    assert r.status_code == 200 and r.get_json()["cast"] == []
    assert client.get("/api/movies/999999999/extras").status_code == 404


def test_person_filmography(client, engine, monkeypatch):
    from app import tmdb
    kgf = engine.search("kgf", n=1)[0]
    tid = engine.tmdb_id(kgf["id"])
    sample = {"id": 7, "name": "Someone", "profile_path": None, "biography": "", "known_for_department": "Acting",
              "movie_credits": {"cast": [{"id": tid, "character": "Rocky"}, {"id": 1, "character": "Unknown film"}],
                                "crew": [{"id": tid, "job": "Original Music Composer"}]}}
    shaped = tmdb._shape_person(sample)
    assert shaped["total"] == 2 and shaped["bio"] is None
    assert tmdb._shape_person({**sample, "biography": "**Naveen** (born 1986)"})["bio"] == "Naveen (born 1986)"
    monkeypatch.setattr(tmdb, "person", lambda pid: shaped if pid == 7 else None)
    j = client.get("/api/people/7").get_json()
    assert [m["id"] for m in j["movies"]] == [kgf["id"]]  # films outside the catalogue are dropped
    assert j["movies"][0]["role"] == "Rocky · Music"
    assert client.get("/api/people/8").status_code == 404


def test_newest_snapshot_wins(tmp_path, monkeypatch):
    import json
    from recsys import data as D
    old, live = tmp_path / "old.json", tmp_path / "live.json"
    old.write_text(json.dumps({"fetched": "2026-12-17", "movies": [], "lists": {"a": [1]}}))
    monkeypatch.setattr(D, "FRESH_PATH", old)
    monkeypatch.setattr(D, "LIVE_FRESH_PATH", live)
    assert D.load_fresh()["lists"] == {"a": [1]}          # no live file yet → committed snapshot
    live.write_text(json.dumps({"fetched": "2026-12-18T03:00:00+00:00", "movies": [], "lists": {"b": [2]}}))
    assert D.load_fresh()["lists"] == {"b": [2]}          # newer refresh wins
    live.write_text("{broken")
    assert D.load_fresh()["lists"] == {"a": [1]}          # a corrupt refresh is ignored


def test_hot_reload_and_refresh_schedule(engine, tmp_path, monkeypatch):
    from app import refresher as R
    ref = R.EngineRef(engine)
    assert ref.cat is engine.cat and ref.current is engine
    r = R.Refresher(ref, every_hours=0)
    r.bundle = tmp_path / "bundle.pkl"
    r._mtime = 0.0
    loaded, ran = [], []
    monkeypatch.setattr(r, "reload", lambda m=None: loaded.append(m))
    monkeypatch.setattr(r, "run_refresh", lambda: ran.append(1))
    r.tick()
    assert loaded == [] and ran == []                    # nothing on disk, auto refresh off
    r.bundle.write_bytes(b"x")
    r.tick()
    assert len(loaded) == 1                              # new bundle on disk → reload
    r.every = 24
    monkeypatch.setattr(engine, "fetched", "2000-01-01")
    monkeypatch.setattr(R.tmdb, "enabled", lambda: False)
    r.tick()
    assert ran == []                                     # no TMDB key → nothing to fetch, skip
    monkeypatch.setattr(R.tmdb, "enabled", lambda: True)
    r.tick()
    assert ran == [1]                                    # snapshot older than 24 h → refresh
    assert R._age_hours(None) == float("inf") and R._age_hours("2999-01-01") < 0
    other = object()
    ref.swap(other)
    assert ref.current is other


def test_in_theatres_flag(client, engine):
    assert client.get("/api/movies/1").get_json()["in_theatres"] is False          # Toy Story (1995)
    showing = [i for i in engine._now_playing if engine.in_theatres(i)]
    if showing:   # depends on the snapshot date; when present the flag reaches the API
        mid = int(engine.cat.movie_ids[showing[0]])
        assert client.get(f"/api/movies/{mid}").get_json()["in_theatres"] is True
