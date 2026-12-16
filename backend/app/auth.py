"""Request authentication.

* ``Authorization: Bearer <Firebase ID token>`` — Google sign-in via Firebase.
  Verified with firebase-admin when ``FIREBASE_PROJECT_ID`` is set.
* ``X-Guest-Id: <uuid>`` — anonymous guest profile kept in the browser, so the
  app is fully usable before signing in (and while Firebase isn't configured).
"""
from __future__ import annotations

import logging
import os
import re
from functools import wraps

from flask import g, jsonify, request

from . import db

_GUEST_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
log = logging.getLogger(__name__)


def firebase_enabled() -> bool:
    return bool(os.getenv("FIREBASE_PROJECT_ID"))


_google_request = None


def _verify(token: str) -> dict | None:
    """Verify a Firebase ID token against Google's public certificates.

    Only the project ID is needed (no service-account file): google-auth checks
    the signature, expiry, issuer and audience.
    """
    if not firebase_enabled():
        return None
    global _google_request
    from google.auth.transport import requests as g_requests
    from google.oauth2 import id_token

    if _google_request is None:
        _google_request = g_requests.Request()
    try:
        claims = id_token.verify_firebase_token(token, _google_request, audience=os.environ["FIREBASE_PROJECT_ID"],
                                                clock_skew_in_seconds=10)
        if claims and claims.get("sub"):
            claims["uid"] = claims["sub"]
            return claims
    except Exception as e:  # invalid / expired token, wrong project, network
        log.warning("Firebase token rejected: %s: %s", type(e).__name__, e)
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
