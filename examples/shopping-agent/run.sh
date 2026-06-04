#!/usr/bin/env bash
# Start the UCP Shopping Agent (backend + frontend) for local dev.
set -euo pipefail
cd "$(dirname "$0")"

# --- backend ---
if [ ! -d backend/.venv ]; then
  echo "▶ creating backend venv…"
  (cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv -r pyproject.toml)
fi
if [ ! -f backend/.env ]; then
  echo "⚠ backend/.env missing — copy backend/.env.example and add BIGMODEL_API_KEY" >&2
fi

echo "▶ starting backend on :8000"
(cd backend && .venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port 8000) &
BACKEND_PID=$!

# --- frontend ---
if [ ! -d frontend/node_modules ]; then
  echo "▶ installing frontend deps…"
  (cd frontend && npm install)
fi
echo "▶ starting frontend on :5173"
(cd frontend && npm run dev) &
FRONTEND_PID=$!

trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true' EXIT INT TERM
echo "✓ open http://localhost:5173  (Ctrl-C to stop)"
wait
