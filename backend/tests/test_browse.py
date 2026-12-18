"""Browse: filters, sorts, paging and a fair language mix on genre pages."""


def test_genre_pages_are_not_english_only(client):
    for g in ("Action", "Drama", "Romance"):
        items = client.get(f"/api/browse?genre={g}&n=24").get_json()["items"]
        assert len(items) == 24 and all(g in m["genres"] for m in items)
        assert sum(m["lang"] != "en" for m in items) >= 6, g


def test_preferred_languages_rise(client):
    items = client.get("/api/browse?genre=Action&n=12&prefer=kn,te").get_json()["items"]
    assert sum(m["lang"] in ("kn", "te") for m in items) >= 3


def test_filters_and_sorts(client):
    f = client.get("/api/filters").get_json()
    assert {"en", "hi", "kn"} <= {x["code"] for x in f["languages"]} and "popular" in f["sorts"]
    hi = client.get("/api/browse?lang=hi&year_from=2010&year_to=2019&n=30").get_json()["items"]
    assert hi and all(m["lang"] == "hi" and 2010 <= m["year"] <= 2019 for m in hi)
    new = [m["year"] for m in client.get("/api/browse?sort=newest&n=20").get_json()["items"]]
    assert new == sorted(new, reverse=True)
    old = [m["year"] for m in client.get("/api/browse?sort=oldest&n=20").get_json()["items"]]
    assert old == sorted(old)
    az = [m["title"].lower() for m in client.get("/api/browse?sort=title&n=20").get_json()["items"]]
    assert az == sorted(az)
    assert client.get("/api/browse?sort=nope").status_code == 400


def test_paging_never_repeats(client):
    seen = []
    for off in range(0, 96, 24):
        seen += [m["id"] for m in client.get(f"/api/browse?genre=Comedy&n=24&offset={off}").get_json()["items"]]
    assert len(seen) == len(set(seen)) == 96
