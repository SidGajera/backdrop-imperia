#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

API_PID=""
WEB_PID=""

cleanup() {
  echo ""
  echo "Stopping servers..."
  if [ -n "$API_PID" ] && kill -0 "$API_PID" 2>/dev/null; then
    kill "$API_PID" 2>/dev/null || true
  fi
  if [ -n "$WEB_PID" ] && kill -0 "$WEB_PID" 2>/dev/null; then
    kill "$WEB_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "Starting API on http://127.0.0.1:8000 ..."
(cd api && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000) &
API_PID=$!

echo "Starting Web on http://localhost:3000 ..."
(cd web && npm run dev) &
WEB_PID=$!

wait
