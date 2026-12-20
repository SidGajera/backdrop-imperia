#!/usr/bin/env bash
set -euo pipefail

# Native deployment script (no Docker) for staging or production.
# Usage:
#   ./infra/scripts/deploy.sh staging
#   ./infra/scripts/deploy.sh production

TARGET_ENV="${1:-production}"

case "$TARGET_ENV" in
  production)
    APP_DIR="${APP_DIR:-/srv/backdrop-imperia}"
    BRANCH="${BRANCH:-main}"
    API_SERVICE="${API_SERVICE:-backdrop-api}"
    WEB_SERVICE="${WEB_SERVICE:-backdrop-web}"
    API_HEALTH_URL="${API_HEALTH_URL:-http://127.0.0.1:8000/api/v1/health}"
    WEB_HEALTH_URL="${WEB_HEALTH_URL:-http://127.0.0.1:3000/}"
    ENFORCE_PLACEHOLDERS="${ENFORCE_PLACEHOLDERS:-1}"
    ;;
  staging)
    APP_DIR="${APP_DIR:-/srv/backdrop-imperia-staging}"
    BRANCH="${BRANCH:-staging}"
    API_SERVICE="${API_SERVICE:-backdrop-api-staging}"
    WEB_SERVICE="${WEB_SERVICE:-backdrop-web-staging}"
    API_HEALTH_URL="${API_HEALTH_URL:-http://127.0.0.1:8001/api/v1/health}"
    WEB_HEALTH_URL="${WEB_HEALTH_URL:-http://127.0.0.1:3001/}"
    ENFORCE_PLACEHOLDERS="${ENFORCE_PLACEHOLDERS:-0}"
    ;;
  *)
    echo "Usage: $0 [staging|production]"
    exit 2
    ;;
esac

echo "Deploying environment: $TARGET_ENV ($APP_DIR, branch=$BRANCH)"
cd "$APP_DIR"
PREV_COMMIT="$(git rev-parse HEAD)"
echo "Current commit: $PREV_COMMIT"

rollback() {
  echo "ERROR: Deployment failed. Rolling back to $PREV_COMMIT ..."
  git reset --hard "$PREV_COMMIT"
  (cd api && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install --no-deps -e .)
  (cd web && npm ci && npm run build && npm run prepare:standalone)
  sudo systemctl restart "$API_SERVICE" "$WEB_SERVICE"
  echo "Rollback completed for $TARGET_ENV."
  exit 1
}
trap rollback ERR

echo "Fetching latest $BRANCH..."
git fetch origin "$BRANCH"
git checkout "$BRANCH"
git pull --ff-only origin "$BRANCH"

if [ "$ENFORCE_PLACEHOLDERS" = "1" ]; then
  echo "Checking for unresolved [YOUR placeholders..."
  (cd web && npm run check:placeholders)
else
  echo "Staging deploy: checking placeholders (non-blocking)..."
  (cd web && npm run check:placeholders) || echo "WARNING: Placeholders remain on staging."
fi

echo "Running secret scan..."
api/.venv/bin/python scripts/secret_scan.py

echo "Installing API dependencies..."
(cd api && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install --no-deps -e .)

echo "Running database migrations..."
(cd api && .venv/bin/alembic upgrade head)

echo "Installing Web dependencies and building standalone bundle..."
(
  cd web
  npm ci
  npm run build
  npm run prepare:standalone
)

echo "Restarting services ($API_SERVICE, $WEB_SERVICE)..."
sudo systemctl restart "$API_SERVICE"
sudo systemctl restart "$WEB_SERVICE"

echo "Checking API health ($API_HEALTH_URL)..."
for i in $(seq 1 15); do
  if curl -fsS "$API_HEALTH_URL" >/dev/null; then
    echo "API healthy."
    break
  fi
  if [ "$i" -eq 15 ]; then
    echo "API failed health check."
    false
  fi
  sleep 2
done

echo "Checking Web health ($WEB_HEALTH_URL)..."
for i in $(seq 1 15); do
  if curl -fsS "$WEB_HEALTH_URL" >/dev/null; then
    echo "Web healthy."
    break
  fi
  if [ "$i" -eq 15 ]; then
    echo "Web failed health check."
    false
  fi
  sleep 2
done

trap - ERR
echo "Deploy ($TARGET_ENV) succeeded at $(git rev-parse HEAD)."
