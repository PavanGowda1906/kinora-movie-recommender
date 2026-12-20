#!/usr/bin/env bash
# One-time setup: Python env, MovieLens download, model training, frontend deps.
set -euo pipefail
cd "$(dirname "$0")"

echo "▸ Backend environment"
cd backend
if command -v uv >/dev/null 2>&1; then
  [ -d .venv ] || uv venv -q --python 3.12 .venv
  uv pip install -q --python .venv/bin/python -r requirements.txt
else
  # Prefer Python 3.12 or 3.11 (the most tested) over whatever python3 happens to be
  PY=""
  for c in python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
  done
  [ -n "$PY" ] || { echo "✗ Python 3 not found (install Python 3.12, or uv: https://docs.astral.sh/uv/)"; exit 1; }
  [ -d .venv ] || "$PY" -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
[ -f .env ] || cp .env.example .env

if [ ! -f data/ml-latest-small/ratings.csv ]; then
  echo "▸ Downloading MovieLens latest-small"
  mkdir -p data && curl -sSLo data/ml.zip https://files.grouplens.org/datasets/movielens/ml-latest-small.zip
  (cd data && unzip -q -o ml.zip && rm ml.zip)
fi

echo "▸ Training + evaluating models (~40s)"
.venv/bin/python -m scripts.train

echo "▸ Frontend dependencies"
cd ../frontend
[ -f .env.local ] || cp .env.example .env.local
npm install --silent
echo "✓ Setup complete. Run ./dev.sh"
