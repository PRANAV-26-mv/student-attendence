#!/usr/bin/env sh
set -eu

echo "[SCIP] Running Alembic database migrations..."
cd /app/backend
alembic upgrade head

echo "[SCIP] Starting FastAPI backend on 127.0.0.1:8000..."
uvicorn app.main:app --host 127.0.0.1 --port 8000 &

i=0
while [ "$i" -lt 25 ]; do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    echo "[SCIP] Backend healthy."
    break
  fi
  i=$((i + 1))
  sleep 1
done

echo "[SCIP] Starting Next.js frontend on 0.0.0.0:${PORT:-3000}..."
cd /app/frontend
exec /usr/local/bin/node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "${PORT:-3000}"
