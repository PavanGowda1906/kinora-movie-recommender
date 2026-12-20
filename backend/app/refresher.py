"""Keeps the served models current without restarts.

Two jobs on one daemon thread:

* **Hot reload.** When ``artifacts/bundle.pkl`` changes on disk (after
  ``python -m scripts.train`` or ``scripts.refresh``), a new Engine is loaded
  in the background and swapped in. Requests in flight finish on the old one.
* **Auto refresh** (``AUTO_REFRESH_HOURS`` > 0). When the TMDB snapshot is
  older than that, ``scripts.refresh`` runs as a low-priority subprocess:
  fetch trending / new / upcoming / Indian-language films, retrain, write the
  bundle, and the hot reload above picks it up. Failures keep the current
  models and retry an hour later. Skipped when no TMDB key is set.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from recsys.pipeline import ARTIFACT_DIR

from . import tmdb

log = logging.getLogger("kinora.refresh")
BACKEND = Path(__file__).resolve().parent.parent
LOG_PATH = BACKEND / "data" / "refresh.log"


class EngineRef:
    """Stable handle the routes hold; attribute access goes to the current engine."""

    def __init__(self, engine):
        object.__setattr__(self, "_engine", engine)

    def swap(self, engine) -> None:
        object.__setattr__(self, "_engine", engine)

    @property
    def current(self):
        return self._engine

    def __getattr__(self, name):
        return getattr(self._engine, name)


def _age_hours(fetched: str | None) -> float:
    if not fetched:
        return float("inf")
    try:
        t = datetime.fromisoformat(fetched)
    except ValueError:
        return float("inf")
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() / 3600


class Refresher:
    def __init__(self, ref: EngineRef, every_hours: float, poll_seconds: int = 30):
        self.ref, self.every, self.poll = ref, every_hours, poll_seconds
        self.bundle = ARTIFACT_DIR / "bundle.pkl"
        self._mtime = self._stat()
        self.state = "idle"
        self.last_run: str | None = None
        self.last_error: str | None = None
        self._retry_at = 0.0
        self._lock = threading.Lock()

    def _stat(self) -> float:
        try:
            return self.bundle.stat().st_mtime
        except FileNotFoundError:
            return 0.0

    def status(self) -> dict:
        age = _age_hours(self.ref.fetched)
        return {"state": self.state, "auto_every_hours": self.every or None,
                "catalogue_fetched": self.ref.fetched,
                "catalogue_age_hours": None if age == float("inf") else round(age, 1),
                "last_run": self.last_run, "last_error": self.last_error}

    def start(self) -> "Refresher":
        threading.Thread(target=self._loop, name="kinora-refresh", daemon=True).start()
        return self

    def _loop(self) -> None:
        while True:
            try:
                self.tick()
            except Exception:  # never let the thread die
                log.exception("refresh tick failed")
            time.sleep(self.poll)

    def tick(self) -> None:
        m = self._stat()
        if m and m != self._mtime:
            self.reload(m)
        due = self.every > 0 and tmdb.enabled() and _age_hours(self.ref.fetched) >= self.every and time.time() >= self._retry_at
        if due:
            self.run_refresh()

    def reload(self, mtime: float | None = None) -> None:
        from .engine import Engine
        with self._lock:
            self.state = "reloading"
            try:
                eng = Engine()
            except Exception as e:  # half-written or incompatible bundle: keep serving the old one
                self.last_error = f"reload: {e}"
                log.exception("reload failed")
                self.state = "idle"
                return
            self.ref.swap(eng)
            self._mtime = mtime or self._stat()
            self.state = "idle"
            log.info("models reloaded (%d films, snapshot %s)", eng.cat.n_items, eng.fetched)

    def run_refresh(self) -> bool:
        with self._lock:
            self.state = "refreshing"
            self.last_run = datetime.now(timezone.utc).isoformat(timespec="seconds")
            cmd = [sys.executable, "-m", "scripts.refresh"]
            if hasattr(os, "nice"):
                cmd = ["nice", "-n", "10", *cmd]
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_PATH, "a") as out:
                out.write(f"\n=== {self.last_run} refresh ===\n")
                out.flush()
                try:
                    code = subprocess.run(cmd, cwd=BACKEND, stdout=out, stderr=subprocess.STDOUT, timeout=1800).returncode
                except (subprocess.TimeoutExpired, OSError) as e:
                    code, self.last_error = -1, f"refresh: {e}"
            self.state = "idle"
            if code != 0:
                self.last_error = self.last_error or f"refresh exited with {code}; see data/refresh.log"
                self._retry_at = time.time() + 3600
                return False
            self.last_error = None
        self.tick()  # pick the new bundle up straight away
        return True
