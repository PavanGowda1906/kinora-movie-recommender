"""SQLite persistence for app users, ratings, reviews and watchlists."""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", Path(__file__).resolve().parent.parent / "data" / "app.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,              -- 'guest' | 'google'
    name        TEXT,
    email       TEXT,
    photo       TEXT,
    genres      TEXT NOT NULL DEFAULT '[]', -- JSON list chosen at onboarding
    onboarded   INTEGER NOT NULL DEFAULT 0,
    created_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ratings (
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    movie_id    INTEGER NOT NULL,
    rating      REAL NOT NULL CHECK (rating BETWEEN 0.5 AND 5),
    review      TEXT,
    updated_at  REAL NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);
CREATE TABLE IF NOT EXISTS watchlist (
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    movie_id    INTEGER NOT NULL,
    added_at    REAL NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ratings_movie ON ratings(movie_id);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


def init() -> None:
    with connect() as con:
        con.executescript(SCHEMA)
        cols = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
        if "languages" not in cols:  # added after the first release
            con.execute("ALTER TABLE users ADD COLUMN languages TEXT NOT NULL DEFAULT '[]'")


def get_or_create_user(con, uid: str, kind: str, name=None, email=None, photo=None) -> dict:
    row = con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row is None:
        con.execute(
            "INSERT OR IGNORE INTO users (id, kind, name, email, photo, created_at) VALUES (?,?,?,?,?,?)",
            (uid, kind, name, email, photo, time.time()),
        )
    elif kind == "google" and (name, email, photo) != (row["name"], row["email"], row["photo"]):
        con.execute("UPDATE users SET name=?, email=?, photo=? WHERE id=?", (name, email, photo, uid))
    return user_dict(con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())


def user_dict(row) -> dict:
    d = dict(row)
    d["genres"] = json.loads(d["genres"] or "[]")
    d["languages"] = json.loads(d.get("languages") or "[]")
    d["onboarded"] = bool(d["onboarded"])
    return d


def ratings_of(con, uid: str) -> dict[int, float]:
    return {r["movie_id"]: r["rating"] for r in con.execute(
        "SELECT movie_id, rating FROM ratings WHERE user_id = ?", (uid,))}


def watchlist_of(con, uid: str) -> list[int]:
    return [r["movie_id"] for r in con.execute(
        "SELECT movie_id FROM watchlist WHERE user_id = ? ORDER BY added_at DESC", (uid,))]


def merge_users(con, src: str, dst: str) -> None:
    """Move a guest's activity onto their newly signed-in account (dst wins on conflict)."""
    con.execute("""INSERT OR IGNORE INTO ratings (user_id, movie_id, rating, review, updated_at)
                   SELECT ?, movie_id, rating, review, updated_at FROM ratings WHERE user_id = ?""", (dst, src))
    con.execute("""INSERT OR IGNORE INTO watchlist (user_id, movie_id, added_at)
                   SELECT ?, movie_id, added_at FROM watchlist WHERE user_id = ?""", (dst, src))
    s = con.execute("SELECT genres, languages, onboarded FROM users WHERE id = ?", (src,)).fetchone()
    if s and s["onboarded"]:
        con.execute("""UPDATE users SET genres = CASE WHEN onboarded = 1 THEN genres ELSE ? END,
                       languages = CASE WHEN onboarded = 1 THEN languages ELSE ? END, onboarded = 1 WHERE id = ?""",
                    (s["genres"], s["languages"], dst))
    con.execute("DELETE FROM users WHERE id = ?", (src,))
