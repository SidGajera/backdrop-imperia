#!/usr/bin/env bash
set -euo pipefail

# Daily encrypted native MySQL backup with 30-day retention.
# Required env vars:
#   MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD (or ~/.my.cnf)
#   BACKUP_PASSPHRASE (symmetric encryption passphrase stored outside git)
# Optional:
#   BACKUP_DIR (default /var/backups/backdrop-mysql)
#   RETENTION_DAYS (default 30)

BACKUP_DIR="${BACKUP_DIR:-/var/backups/backdrop-mysql}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_DATABASE="${MYSQL_DATABASE:-backdrop}"

: "${BACKUP_PASSPHRASE:?BACKUP_PASSPHRASE must be set}"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/${MYSQL_DATABASE}_${TIMESTAMP}.sql.gz.gpg"

mysqldump \
  --host="$MYSQL_HOST" \
  --port="$MYSQL_PORT" \
  --single-transaction \
  --routines \
  --triggers \
  --events \
  --set-gtid-purged=OFF \
  "$MYSQL_DATABASE" \
  | gzip -9 \
  | gpg --batch --yes --passphrase "$BACKUP_PASSPHRASE" --symmetric --cipher-algo AES256 -o "$OUT_FILE"

chmod 600 "$OUT_FILE"
echo "Backup written to $OUT_FILE"

find "$BACKUP_DIR" -name "${MYSQL_DATABASE}_*.sql.gz.gpg" -type f -mtime +"$RETENTION_DAYS" -delete
echo "Pruned backups older than ${RETENTION_DAYS} days."
