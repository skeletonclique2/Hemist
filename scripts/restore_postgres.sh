#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"
: "${BACKUP_FILE:?BACKUP_FILE must point to a .dump backup}"

test -f "$BACKUP_FILE"
echo "Restoring $BACKUP_FILE into ai_agents. Existing data will be replaced."
read -r -p "Type RESTORE to continue: " confirmation
test "$confirmation" = "RESTORE"

docker compose exec -T postgres pg_restore \
  -U ai_user -d ai_agents --clean --if-exists --no-owner \
  < "$BACKUP_FILE"
echo "Restore completed. Run the readiness and migration checks before serving traffic."
