"""Refresh the TMDB layer and retrain, as the server's auto-refresh does.

    python -m scripts.refresh

Fetches trending, now-playing, upcoming and Indian-language films into
data/fresh.json (git-ignored; the committed catalog/fresh.json stays as the
fallback), then retrains every model. A running server notices the new
bundle and swaps it in without a restart.
"""
import sys

from recsys.data import LIVE_FRESH_PATH
from recsys.pipeline import run
from scripts import fetch_fresh

if __name__ == "__main__":
    fetch_fresh.main(LIVE_FRESH_PATH)
    run()
    sys.exit(0)
