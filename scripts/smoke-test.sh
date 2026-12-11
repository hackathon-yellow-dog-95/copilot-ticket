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

echo "Checking a Ticket can be raised through nginx"
curl -fsS -c "$jar" -X POST "$BASE_URL/api/auth/login" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"password\":\"smoke-password\"}" >/dev/null || fail "login failed"
ticket=$(curl -fsS -b "$jar" -X POST "$BASE_URL/api/tickets" -H 'Content-Type: application/json' \
  -d '{"title":"Smoke Ticket","description":"Raised by the smoke test"}') || fail "raising a Ticket failed"
number=$(echo "$ticket" | sed -n 's/.*"number":\([0-9][0-9]*\).*/\1/p')
[ -n "$number" ] || fail "no Ticket Number in: $ticket"
for page in "tickets/new" "tickets/$number"; do
  curl -fsS "$BASE_URL/$page" | grep -q '<div id="root">' || fail "/$page not served"
done

echo "Checking a Comment appears in the Ticket's Timeline"
curl -fsS -b "$jar" -X POST "$BASE_URL/api/tickets/$number/comments" -H 'Content-Type: application/json' \
  -d '{"body":"Smoke Comment"}' >/dev/null || fail "adding a Comment failed"
curl -fsS -b "$jar" "$BASE_URL/api/tickets/$number/timeline" | grep -q '"body":"Smoke Comment"' \
  || fail "Comment missing from Timeline"

echo "Checking the Requester can edit the description while Open"
curl -fsS -b "$jar" -X PATCH "$BASE_URL/api/tickets/$number" -H 'Content-Type: application/json' \
  -d '{"description":"Edited by the smoke test"}' | grep -q '"description":"Edited by the smoke test"' \
  || fail "editing the Ticket failed"

echo "Checking the Requester can Close the Ticket and it shows as a Ticket Event"
curl -fsS -b "$jar" -X POST "$BASE_URL/api/tickets/$number/status" -H 'Content-Type: application/json' \
  -d '{"status":"closed"}' | grep -q '"status":"closed"' || fail "closing the Ticket failed"
curl -fsS -b "$jar" "$BASE_URL/api/tickets/$number/timeline" | grep -q '"type":"event","id":[0-9]*,.*"kind":"status"' \
  || fail "Status Ticket Event missing from Timeline"

ticket_survives() {
  for _ in $(seq 1 30); do
    if curl -fsS -b "$jar" "$BASE_URL/api/tickets/$number" 2>/dev/null | grep -q '"title":"Smoke Ticket"'; then
      return 0
    fi
    sleep 1
  done
  fail "Ticket #$number missing after $1"
}

echo "Checking the Ticket survives a db restart"
docker compose restart db
ticket_survives "db restart"

echo "Checking the Ticket survives recreating db with its volume"
docker compose up -d --force-recreate --wait db
ticket_survives "db recreate"

echo "SMOKE OK"
