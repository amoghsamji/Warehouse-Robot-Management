#!/usr/bin/env sh
set -e
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env
docker compose up -d db
if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
  (backend/.venv/bin/python -m pip install -q -r backend/requirements.txt 2>/dev/null || backend/.venv/Scripts/python -m pip install -q -r backend/requirements.txt)
fi
PY=backend/.venv/bin/python; [ -x "$PY" ] || PY=backend/.venv/Scripts/python
(cd backend && "../$PY" -m app) &
[ -d frontend/node_modules ] || npm install --prefix frontend
npm run dev --prefix frontend &
echo "Open http://localhost:5173  (API docs: http://127.0.0.1:8000/docs)"
wait
