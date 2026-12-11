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

jar=".smoke-cookies.$$"

cleanup() {
  rm -f "$jar"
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

echo "Checking sign-in and register pages are served"
for page in sign-in register; do
  curl -fsS "$BASE_URL/$page" | grep -q '<div id="root">' || fail "/$page not served"
done

echo "Checking register, sign in, current User and sign out through nginx"
email="smoke-$(date +%s)-$RANDOM@example.com"
curl -fsS -X POST "$BASE_URL/api/auth/register" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"display_name\":\"Smoke\",\"password\":\"smoke-password\",\"role\":\"agent\"}" \
  | grep -q '"role":"customer"' || fail "register did not create a Customer"
curl -fsS -c "$jar" -X POST "$BASE_URL/api/auth/login" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"password\":\"smoke-password\"}" >/dev/null || fail "login failed"
grep -q '#HttpOnly_' "$jar" || fail "session cookie is not httpOnly"
curl -fsS -b "$jar" "$BASE_URL/api/auth/me" | grep -q "\"email\":\"$email\"" || fail "current User not returned"
curl -fsS -b "$jar" -c "$jar" -X POST "$BASE_URL/api/auth/logout" >/dev/null || fail "logout failed"
[ "$(curl -s -o /dev/null -w '%{http_code}' -b "$jar" "$BASE_URL/api/auth/me")" = 401 ] || fail "still signed in after logout"

echo "SMOKE OK"
