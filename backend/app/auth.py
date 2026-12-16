"""Request authentication.

* ``Authorization: Bearer <Firebase ID token>`` — Google sign-in via Firebase.
  Verified with firebase-admin when ``FIREBASE_PROJECT_ID`` is set.
* ``X-Guest-Id: <uuid>`` — anonymous guest profile kept in the browser, so the
  app is fully usable before signing in (and while Firebase isn't configured).
"""
from __future__ import annotations

import os
import re
from functools import wraps

from flask import g, jsonify, request

from . import db

_GUEST_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_firebase_ready = None


def firebase_enabled() -> bool:
    global _firebase_ready
    if _firebase_ready is None:
        pid = os.getenv("FIREBASE_PROJECT_ID")
        if not pid:
            _firebase_ready = False
        else:
            import firebase_admin
            if not firebase_admin._apps:
                firebase_admin.initialize_app(options={"projectId": pid})
            _firebase_ready = True
    return _firebase_ready


def _verify(token: str) -> dict | None:
    if not firebase_enabled():
        return None
    from firebase_admin import auth as fb_auth
    try:
        return fb_auth.verify_id_token(token, clock_skew_seconds=10)
    except Exception:  # invalid / expired / revoked token
        return None


def guest_id() -> str | None:
    gid = (request.headers.get("X-Guest-Id") or "").lower()
    return f"guest:{gid}" if _GUEST_RE.match(gid) else None


def current_user(con) -> dict | None:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        claims = _verify(header[7:])
        if claims:
            return db.get_or_create_user(con, f"google:{claims['uid']}", "google",
                                         claims.get("name"), claims.get("email"), claims.get("picture"))
    gid = guest_id()
    if gid:
        return db.get_or_create_user(con, gid, "guest", "Guest")
    return None


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        with db.connect() as con:
            user = current_user(con)
            if user is None:
                return jsonify(error="Sign in or send an X-Guest-Id header"), 401
            g.user, g.con = user, con
            return fn(*a, **kw)
    return wrapper
