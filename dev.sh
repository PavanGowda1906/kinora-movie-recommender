#!/usr/bin/env bash
# Start the Flask API (:5001) and the Next.js app (:3000). Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")"
MODE="${1:-dev}"   # ./dev.sh        → hot-reload dev server
                   # ./dev.sh prod   → optimised build (fastest, use for demos)

(cd backend && .venv/bin/python wsgi.py) &
API=$!
trap 'kill $API 2>/dev/null' EXIT

cd frontend
if [ "$MODE" = "prod" ]; then
  npx next build && npx next start -H 0.0.0.0 -p 3000
else
  npx next dev -H 0.0.0.0 -p 3000
fi
