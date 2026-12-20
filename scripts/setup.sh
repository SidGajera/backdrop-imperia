#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f ".env" ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
  echo "Please review .env and confirm MYSQL_PASSWORD matches your local MySQL user."
fi

MEDIA_ROOT="$(grep -E '^MEDIA_LOCAL_ROOT=' .env | cut -d '=' -f2- || echo '../media-storage')"
mkdir -p "$MEDIA_ROOT"

echo "Setting up Python virtual environment in api/.venv..."
if command -v uv >/dev/null 2>&1; then
  uv venv api/.venv
  uv pip install --python api/.venv/bin/python -e "api[dev]"
else
  python3 -m venv api/.venv
  api/.venv/bin/pip install --upgrade pip
  api/.venv/bin/pip install -r api/requirements-dev.txt
  api/.venv/bin/pip install --no-deps -e api
fi

echo "Installing frontend dependencies in web/..."
(cd web && npm install)

echo "Applying Alembic migrations..."
(cd api && .venv/bin/alembic upgrade head)

echo "Running idempotent seed script..."
(cd api && .venv/bin/python scripts/seed.py)

echo "Setup complete. Start both servers with ./scripts/dev.sh"
