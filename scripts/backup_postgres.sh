#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_DIR"
docker compose exec -T postgres pg_dump \
  -U ai_user -d ai_agents --format=custom \
  > "$BACKUP_DIR/ai_agents_${STAMP}.dump"

find "$BACKUP_DIR" -type f -name 'ai_agents_*.dump' -mtime "+$RETENTION_DAYS" -delete
echo "Created backup: $BACKUP_DIR/ai_agents_${STAMP}.dump"
