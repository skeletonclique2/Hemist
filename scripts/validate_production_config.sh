#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"
: "${SECRET_KEY:?SECRET_KEY must be set}"

if [ "${#SECRET_KEY}" -lt 32 ]; then
  echo "SECRET_KEY must be at least 32 characters" >&2
  exit 1
fi

test -f init.sql
test -f migrations/001_productionization.sql
test -f monitoring/prometheus.yml
test -f monitoring/alerts.yml

POSTGRES_PASSWORD="$POSTGRES_PASSWORD" docker compose config --quiet
echo "Hemist production configuration: PASS"
