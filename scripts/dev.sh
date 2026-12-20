#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -x "api/.venv/bin/python" ]; then
  echo "ERROR: api/.venv not found. Run ./scripts/setup.sh first." >&2
  exit 1
fi

echo "Checking MySQL database connectivity..."
if ! api/.venv/bin/python -c "import sys; sys.path.insert(0, 'api'); from sqlalchemy import text; from app.core.database import get_engine; c = get_engine().connect(); c.execute(text('SELECT 1')); c.close()" >/dev/null 2>&1; then
  echo "ERROR: MySQL is unreachable. Start MySQL and check .env before running scripts/dev.sh." >&2
  exit 1
fi
echo "MySQL reachable."

echo "Starting API + local media server on http://127.0.0.1:8000 ..."
(cd api && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) &
API_PID=$!

cleanup() {
  kill "$API_PID" "${WEB_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for i in $(seq 1 25); do
  if curl -sf http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
    echo "API healthy (database + local media server ready)."
    break
  fi
  if [ "$i" -eq 25 ]; then
    echo "ERROR: API health check failed at http://127.0.0.1:8000/api/v1/health." >&2
    exit 1
  fi
  sleep 0.5
done

echo "Starting Web on http://localhost:3000 ..."
(cd web && npm run dev) &
WEB_PID=$!

wait "$API_PID" "$WEB_PID"
