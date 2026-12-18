"""Search quality: real queries people type, with the film that must come first (or in the top 3)."""
import time

import pytest

TOP1 = [
    ("kgf", "K.G.F: Chapter 1"),
    ("kgf 2", "K.G.F: Chapter 2"),
    ("kgf chapter 2", "K.G.F: Chapter 2"),
    ("interstellar", "Interstellar"),
    ("interstelar", "Interstellar"),
    ("intersteller", "Interstellar"),
    ("baahubali beginning", "Bāhubali: The Beginning"),
    ("bahubali 2", "Bāhubali 2: The Conclusion"),
    ("rrr", "RRR"),
    ("pushpa 2", "Pushpa 2 - The Rule"),
    ("kantara", "Kantara"),
    ("the dark knight", "The Dark Knight"),
    ("dark night", "The Dark Knight"),
    ("avengers endgame", "Avengers: Endgame"),
    ("3 idiots", "3 Idiots"),
    ("three idiots", "3 Idiots"),
    ("godfather", "The Godfather"),
    ("the godfather", "The Godfather"),
    ("matrix", "The Matrix"),
    ("lotr", "The Lord of the Rings: The Fellowship of the Ring"),
    ("ddlj", "Dilwale Dulhania Le Jayenge"),
    ("wall-e", "WALL·E"),
    ("walle", "WALL·E"),
    ("spiderman", "Spider-Man"),
    ("toy story 3", "Toy Story 3"),
    ("toy story iii", "Toy Story 3"),
    ("shawshank", "The Shawshank Redemption"),
    ("shawshenk redemption", "The Shawshank Redemption"),
    ("pulp fiction", "Pulp Fiction"),
    ("salaar", "Salaar: Part 1 - Ceasefire"),
    ("jawan", "Jawan"),
    ("dangal", "Dangal"),
    ("drishyam 2", "Drishyam 2"),
    ("leo", "Leo"),
    ("amelie", "Amelie"),
    ("premam 2015", "Premam"),
    ("12th fail", "12th Fail"),
    ("lagaan", "Lagaan: Once Upon a Time in India"),
]


@pytest.mark.parametrize("q,want", TOP1)
def test_top_result(engine, q, want):
    got = [m["title"] for m in engine.search(q, n=5)]
    assert got and got[0] == want, f"{q!r} → {got[:3]}"


def test_no_false_positives(engine):
    assert engine.search("qqqzzzx") == [] and engine.search("zzqqxxnotamovie") == []
    # "wall e" must not match "dilWALE ... lE jayenge" by loose substrings
    assert "Dilwale Dulhania Le Jayenge" not in [m["title"] for m in engine.search("wall-e", n=5)]


def test_search_is_fast(engine):
    qs = [q for q, _ in TOP1]
    t = time.perf_counter()
    for q in qs:
        engine.search(q)
    per = (time.perf_counter() - t) / len(qs) * 1000
    assert per < 25, f"{per:.1f} ms per query"


def test_last_resort_spelling(engine):
    assert engine.search("devra", n=3)[0]["title"].startswith("Devara")


def test_series_are_searchable(engine):
    assert any(m["title"] == "Harry Potter and the Sorcerer's Stone" for m in engine.search("harry potter", n=3))
    for q, title in (("squid game", "Squid Game"), ("breaking bad", "Breaking Bad"), ("panchayat", "Panchayat")):
        top = engine.search(q, n=1)[0]
        assert top["title"] == title and top["kind"] == "tv"
