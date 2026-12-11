#!/usr/bin/env bash
# Compose smoke test: builds and starts the full stack, then exercises it through nginx on :8080.
# Usage: scripts/smoke-test.sh            (leaves the stack running)
#        KEEP_STACK=0 scripts/smoke-test.sh (tears it down, volume included)
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:${WEB_PORT:-8080}}"
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  cp .env.example .env
fi

cleanup() {
  if [ "${KEEP_STACK:-1}" = "0" ]; then
    docker compose down -v
  fi
}
trap cleanup EXIT

docker compose up -d --build --wait

fail() { echo "SMOKE FAIL: $*" >&2; docker compose logs --tail=50 >&2; exit 1; }

echo "Checking published ports"
for svc in db api; do
  [ -z "$(docker port "$(docker compose ps -q "$svc")")" ] || fail "$svc must not publish a port"
done
[ -n "$(docker port "$(docker compose ps -q web)")" ] || fail "web must publish a port"

echo "Checking health through nginx"
body=$(curl -fsS "$BASE_URL/api/health") || fail "health endpoint unreachable"
[ "$body" = '{"status":"ok","database":"ok"}' ] || fail "unexpected health body: $body"

echo "Checking OpenAPI docs through nginx"
curl -fsS "$BASE_URL/api/openapi.json" | grep -q '"/api/health"' || fail "OpenAPI schema missing /api/health"

echo "Checking frontend is served"
curl -fsS "$BASE_URL/" | grep -q '<div id="root">' || fail "frontend index not served"

echo "SMOKE OK"
