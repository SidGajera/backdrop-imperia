#!/usr/bin/env bash
set -euo pipefail

# Decrypt and restore a backup produced by infra/mysql/backup.sh.
# Usage: BACKUP_PASSPHRASE=... ./infra/mysql/restore.sh /var/backups/backdrop-mysql/backdrop_YYYYMMDDTHHMMSSZ.sql.gz.gpg

BACKUP_FILE="${1:-}"
MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_DATABASE="${MYSQL_DATABASE:-backdrop}"

if [ -z "$BACKUP_FILE" ] || [ ! -f "$BACKUP_FILE" ]; then
  echo "Usage: BACKUP_PASSPHRASE=... $0 <path-to-backup.sql.gz.gpg>"
  exit 1
fi

: "${BACKUP_PASSPHRASE:?BACKUP_PASSPHRASE must be set}"

echo "Restoring $BACKUP_FILE into database '$MYSQL_DATABASE' on ${MYSQL_HOST}:${MYSQL_PORT}..."
gpg --batch --passphrase "$BACKUP_PASSPHRASE" --decrypt "$BACKUP_FILE" \
  | gunzip -c \
  | mysql --host="$MYSQL_HOST" --port="$MYSQL_PORT" "$MYSQL_DATABASE"

echo "Restore complete."
