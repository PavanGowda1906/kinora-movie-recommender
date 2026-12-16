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
  [ -d .venv ] || python3 -m venv .venv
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
