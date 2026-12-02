#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"
API_URL="${API_URL:-http://localhost:8000}"
PROM_URL="${PROM_URL:-http://localhost:9090}"
# Use a throwaway Compose project so credentials and database state from a
# developer's normal stack can never contaminate the integration run.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-hemist-integration-$$}"

cleanup() {
  docker compose down --volumes --remove-orphans
}
trap cleanup EXIT

docker compose up -d --build

for attempt in $(seq 1 60); do
  if curl --fail --silent "$API_URL/ready" >/tmp/hemist-ready.json; then
    break
  fi
  if [ "$attempt" -eq 60 ]; then
    echo "API did not become ready" >&2
    docker compose ps
    exit 1
  fi
  sleep 2
done

curl --fail --silent "$PROM_URL/-/ready" >/dev/null
curl --fail --silent "$API_URL/metrics" | grep -q 'hemist_workflow_queue_depth'

if [ "${RUN_JOB_SMOKE:-false}" = "true" ]; then
  : "${AUTH_TOKEN:?AUTH_TOKEN must be set when RUN_JOB_SMOKE=true}"
  job_response="$(curl --fail --silent --request POST "$API_URL/api/v1/content-jobs" \
    --header "Authorization: Bearer $AUTH_TOKEN" \
    --header 'Content-Type: application/json' \
    --header 'Idempotency-Key: integration-smoke-job-001' \
    --data '{"topic":"Integration smoke test","target_length":300}')"
  echo "$job_response" | grep -q '"id"'
  echo "Durable job submission: PASS"
fi

echo "Hemist integration smoke test passed"
cat /tmp/hemist-ready.json
