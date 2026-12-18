"""Flask API for the movie recommender."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from flask_cors import CORS

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from . import auth, db, tmdb  # noqa: E402
from .engine import Engine  # noqa: E402
from .refresher import EngineRef, Refresher  # noqa: E402

UPCOMING_PATH = Path(__file__).resolve().parent.parent / "data" / "upcoming.json"
LISTS = ("popular", "top_rated", "trending", "hidden_gems", "new_releases", "series")


def _int(name, default, lo=1, hi=60):
    try:
        return max(lo, min(hi, int(request.args.get(name, default))))
    except ValueError:
        return default


def create_app(engine: Engine | None = None) -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False
    CORS(app, resources={r"/api/*": {"origins": os.getenv("CORS_ORIGINS", "*").split(",")}})
    db.init()
    eng = EngineRef(engine or Engine())
    # Hot-reload new bundles and (if AUTO_REFRESH_HOURS > 0) refresh the TMDB layer on a schedule.
    # Off for injected engines (tests) and when REFRESH_THREAD=0.
    refresher = Refresher(eng, float(os.getenv("AUTO_REFRESH_HOURS", "0") or 0))
    if engine is None and os.getenv("REFRESH_THREAD", "1") != "0":
        refresher.start()
    app.extensions["kinora_refresher"] = refresher

    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="Not found"), 404

    @app.errorhandler(Exception)
    def crashed(e):
        code = getattr(e, "code", 500)
        if code == 500:
            app.logger.exception(e)
        return jsonify(error=getattr(e, "description", "Server error")), code if isinstance(code, int) else 500

    # ------------------------------------------------------------ public
    @app.get("/api/health")
    def health():
        return {"ok": True, "movies": eng.cat.n_items, "alpha": eng.alpha,
                "collaborative": eng.collab_name, "tmdb": tmdb.enabled(),
                "firebase": auth.firebase_enabled(), "catalogue": refresher.status()}

    @app.get("/api/genres")
    def genres():
        return {"genres": [{"name": k, "count": v} for k, v in eng.genre_counts.items()]}

    @app.get("/api/languages")
    def languages():
        return {"languages": eng.languages}

    @app.get("/api/browse")
    def browse():
        args = request.args
        sort = args.get("sort", "popular")
        if sort not in eng.SORTS:
            return jsonify(error=f"sort must be one of {', '.join(eng.SORTS)}"), 400

        def num(k, cast=int):
            try:
                return cast(args[k]) if args.get(k) else None
            except ValueError:
                return None
        return {"items": eng.browse(n=_int("n", 24), offset=_int("offset", 0, 0, 20000), genre=args.get("genre") or None,
                                    lang=args.get("lang") or None, sort=sort, year_from=num("year_from"),
                                    year_to=num("year_to"), min_rating=num("min_rating", float),
                                    kind=args.get("kind") or None,
                                    prefer=[c for c in args.get("prefer", "").split(",") if c][:6] or None)}

    @app.get("/api/filters")
    def filters():
        years = eng.year[eng.eligible & (eng.year > 0)]
        langs = eng.all_languages if request.args.get("kind") != "tv" else eng.languages_for(eng.eligible_tv, 5)
        return {"genres": [g for g, k in sorted(eng.genre_counts.items(), key=lambda kv: -kv[1]) if k >= 20],
                "languages": langs, "sorts": list(eng.SORTS),
                "years": [int(years.min()), int(years.max())]}

    @app.get("/api/lists/<name>")
    def lists(name):
        kw = {"n": _int("n", 20), "offset": _int("offset", 0, 0, 5000), "genre": request.args.get("genre")}
        if name.startswith("lang_") and name[5:] in {x["code"] for x in eng.languages}:
            return {"items": eng.by_language(name[5:], **kw)}
        if name not in LISTS:
            return jsonify(error="Unknown list"), 404
        return {"items": getattr(eng, name)(**kw)}

    @app.get("/api/home")
    def home():
        """Everything the explore page needs in one round-trip."""
        return {
            "spotlight": eng.spotlight() or eng.popular(n=7),
            "trending": eng.trending(n=16),
            "new_releases": eng.new_releases(n=16),
            "languages": [{**l, "items": eng.by_language(l["code"], n=16)} for l in eng.languages if l["code"] != "en"],
            "top_rated": eng.top_rated(n=16),
            "popular": eng.popular(n=16),
            "hidden_gems": eng.hidden_gems(n=16),
            "series": eng.series(n=16),
            "fetched": eng.fetched,
        }

    @app.get("/api/search")
    def search():
        return {"items": eng.search(request.args.get("q", ""), n=_int("n", 24))}

    @app.get("/api/movies/<int:movie_id>")
    def movie(movie_id):
        d = eng.detail(movie_id)
        if d is None:
            return jsonify(error="Movie not found"), 404
        with db.connect() as con:
            rows = con.execute(
                """SELECT r.rating, r.review, r.updated_at, u.name, u.photo, u.kind FROM ratings r
                   JOIN users u ON u.id = r.user_id
                   WHERE r.movie_id = ? AND r.review IS NOT NULL AND r.review != ''
                   ORDER BY r.updated_at DESC LIMIT 30""", (movie_id,)).fetchall()
            d["reviews"] = [dict(r) for r in rows]
            user = auth.current_user(con)
            if user:
                mine = con.execute("SELECT rating, review FROM ratings WHERE user_id=? AND movie_id=?",
                                   (user["id"], movie_id)).fetchone()
                d["my_rating"] = dict(mine) if mine else None
                d["in_watchlist"] = con.execute("SELECT 1 FROM watchlist WHERE user_id=? AND movie_id=?",
                                                (user["id"], movie_id)).fetchone() is not None
        return d

    @app.get("/api/movies/<int:movie_id>/extras")
    def movie_extras(movie_id):
        tid = eng.tmdb_id(movie_id)
        if tid is None and movie_id not in eng.cat.index:
            return jsonify(error="Movie not found"), 404
        data = tmdb.extras(tid) if tid is not None else None
        resp = jsonify(data or {"cast": [], "crew": [], "trailer": None, "providers": None})
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.get("/api/people/search")
    def people_search():
        return {"items": tmdb.search_people(request.args.get("q", ""))}

    @app.get("/api/people/<int:person_id>")
    def person(person_id):
        p = tmdb.person(person_id)
        if not p:
            return jsonify(error="Person not found"), 404
        out = {k: v for k, v in p.items() if k != "credits"}
        out["movies"] = eng.filmography(p["credits"])
        return out

    @app.get("/api/upcoming")
    def upcoming():
        from datetime import datetime, timedelta, timezone
        items = eng.upcoming() or (json.loads(UPCOMING_PATH.read_text()) if UPCOMING_PATH.exists() else [])
        cutoff = datetime.now(timezone.utc) - timedelta(days=14)  # keep "Out now" for two weeks, then drop
        items = [x for x in items if datetime.fromisoformat(x["release"]) > cutoff]
        return {"items": items, "now": time.time()}

    @app.get("/api/metrics")
    def metrics():
        return eng.metrics

    @app.get("/api/onboarding")
    def onboarding():
        return {"items": eng.onboarding_pool(), "genres": list(eng.genre_counts), "languages": eng.languages}

    # ------------------------------------------------------------ user
    @app.get("/api/me")
    @auth.login_required
    def me():
        return _me_payload()

    def _me_payload():
        r = db.ratings_of(g.con, g.user["id"])
        return {"user": g.user, "stats": {"ratings": len(r), "watchlist": len(db.watchlist_of(g.con, g.user["id"]))},
                "taste": eng.taste_profile(r)}

    @app.patch("/api/me")
    @auth.login_required
    def update_me():
        body = request.get_json(silent=True) or {}
        if "genres" in body:
            gs = [x for x in body["genres"] if x in eng.genre_counts][:12]
            g.con.execute("UPDATE users SET genres=? WHERE id=?", (json.dumps(gs), g.user["id"]))
        if isinstance(body.get("languages"), list):
            codes = {x["code"] for x in eng.languages}
            ls = [x for x in body["languages"] if x in codes][:8]
            g.con.execute("UPDATE users SET languages=? WHERE id=?", (json.dumps(ls), g.user["id"]))
        if body.get("onboarded"):
            g.con.execute("UPDATE users SET onboarded=1 WHERE id=?", (g.user["id"],))
        if g.user["kind"] == "guest" and isinstance(body.get("name"), str):
            g.con.execute("UPDATE users SET name=? WHERE id=?", (body["name"].strip()[:40] or "Guest", g.user["id"]))
        g.user = db.user_dict(g.con.execute("SELECT * FROM users WHERE id=?", (g.user["id"],)).fetchone())
        return _me_payload()

    @app.post("/api/auth/merge")
    @auth.login_required
    def merge():
        """Called right after Google sign-in to carry over guest activity."""
        gid = auth.guest_id()
        if g.user["kind"] == "google" and gid:
            db.merge_users(g.con, gid, g.user["id"])
            g.user = db.user_dict(g.con.execute("SELECT * FROM users WHERE id=?", (g.user["id"],)).fetchone())
        return _me_payload()

    @app.get("/api/me/ratings")
    @auth.login_required
    def my_ratings():
        rows = g.con.execute("SELECT movie_id, rating, review, updated_at FROM ratings WHERE user_id=? "
                             "ORDER BY updated_at DESC", (g.user["id"],)).fetchall()
        items = []
        for r in rows:
            i = eng.cat.index.get(r["movie_id"])
            if i is not None:
                items.append(eng.card(i, {"my_rating": r["rating"], "review": r["review"], "rated_at": r["updated_at"]}))
        eng._prefetch([eng.cat.index[x["id"]] for x in items])
        return {"items": items}

    @app.put("/api/ratings/<int:movie_id>")
    @auth.login_required
    def rate(movie_id):
        if movie_id not in eng.cat.index:
            return jsonify(error="Movie not found"), 404
        body = request.get_json(silent=True) or {}
        try:
            rating = round(float(body.get("rating")) * 2) / 2
        except (TypeError, ValueError):
            return jsonify(error="rating must be a number between 0.5 and 5"), 400
        if not 0.5 <= rating <= 5:
            return jsonify(error="rating must be between 0.5 and 5"), 400
        review = body.get("review")
        review = review.strip()[:1000] if isinstance(review, str) and review.strip() else None
        g.con.execute("""INSERT INTO ratings (user_id, movie_id, rating, review, updated_at) VALUES (?,?,?,?,?)
                         ON CONFLICT(user_id, movie_id) DO UPDATE SET rating=excluded.rating,
                         review=excluded.review, updated_at=excluded.updated_at""",
                      (g.user["id"], movie_id, rating, review, time.time()))
        return {"ok": True, "movieId": movie_id, "rating": rating, "review": review}

    @app.delete("/api/ratings/<int:movie_id>")
    @auth.login_required
    def unrate(movie_id):
        g.con.execute("DELETE FROM ratings WHERE user_id=? AND movie_id=?", (g.user["id"], movie_id))
        return {"ok": True}

    @app.get("/api/watchlist")
    @auth.login_required
    def watchlist():
        ids = [m for m in db.watchlist_of(g.con, g.user["id"]) if m in eng.cat.index]
        return {"items": eng._cards([eng.cat.index[m] for m in ids])}

    @app.put("/api/watchlist/<int:movie_id>")
    @auth.login_required
    def add_watch(movie_id):
        if movie_id not in eng.cat.index:
            return jsonify(error="Movie not found"), 404
        g.con.execute("INSERT OR IGNORE INTO watchlist (user_id, movie_id, added_at) VALUES (?,?,?)",
                      (g.user["id"], movie_id, time.time()))
        return {"ok": True}

    @app.delete("/api/watchlist/<int:movie_id>")
    @auth.login_required
    def del_watch(movie_id):
        g.con.execute("DELETE FROM watchlist WHERE user_id=? AND movie_id=?", (g.user["id"], movie_id))
        return {"ok": True}

    @app.get("/api/recommendations")
    @auth.login_required
    def recommendations():
        alpha = request.args.get("alpha", type=float)
        model = request.args.get("model", "hybrid")
        if model not in ("hybrid", "content", "item_cf", "user_cf", "svd"):
            return jsonify(error="Unknown model"), 400
        ratings = db.ratings_of(g.con, g.user["id"])
        exclude = set(db.watchlist_of(g.con, g.user["id"])) if request.args.get("hide_watchlist") else None
        return eng.recommend(ratings, n=_int("n", 24), alpha=alpha, genres=g.user["genres"],
                             exclude=exclude, model=model, genre=request.args.get("genre"),
                             languages=g.user.get("languages"), lang=request.args.get("lang") or None,
                             new_only=bool(request.args.get("new")),
                             kind="tv" if request.args.get("kind") == "tv" else None)

    return app
