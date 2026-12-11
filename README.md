# copilot-ticket

Jespers ticket system: a containerised helpdesk (React + FastAPI + PostgreSQL). Terminology follows [`GLOSSARY.md`](GLOSSARY.md).

## Running

```sh
cp .env.example .env   # then replace every secret in .env
docker compose up -d --build
```

Open <http://localhost:8080>. Only the `web` container (nginx) is published; it serves the frontend and proxies `/api` to the API on the same origin ([ADR 0001](docs/adr/0001-session-jwt-in-httponly-cookie.md)). The API waits for a healthy database and applies migrations on startup.

- Health: <http://localhost:8080/api/health>
- OpenAPI docs: <http://localhost:8080/api/docs> (schema at `/api/openapi.json`)

On startup the API seeds the first Agent from `SEED_AGENT_EMAIL`, `SEED_AGENT_PASSWORD` and `SEED_AGENT_DISPLAY_NAME` unless a User with that email already exists, so restarts never duplicate it or reset its password. Everyone else registers at `/register` and gets the Customer Role. Sessions last 8 hours in an `httpOnly` cookie; set `COOKIE_SECURE=true` when the site is served over HTTPS.

Set `WEB_PORT` in `.env` to publish on a port other than 8080. Database data lives in the `db-data` named volume and survives restarts and rebuilds.

### Development (hot reload)

```sh
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

The API runs `uvicorn --reload` against the mounted `api/` source; the frontend runs the Vite dev server on port 8080, which proxies `/api` like nginx does. The base `docker-compose.yml` stays production-like.

## Backup

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > backup-$(date +%F).dump
```

Restore with `docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backup-YYYY-MM-DD.dump`.

## Tests

API tests drive the app over HTTP against a real PostgreSQL. The schema is rebuilt with Alembic migrations at the start of the run and every table is truncated after each test.

```sh
docker run -d --name ticketing-test-pg -p 55432:5432 \
  -e POSTGRES_USER=ticketing -e POSTGRES_PASSWORD=ticketing -e POSTGRES_DB=ticketing_test \
  postgres:16-alpine
cd api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

Point the suite at another database with `TEST_DATABASE_URL` (it drops and recreates the `public` schema, so never use a real database).

Compose smoke test (builds and starts the full stack, then checks it through nginx): `KEEP_STACK=0 scripts/smoke-test.sh`.

CI (`.github/workflows/ci.yml`) runs both on every pull request.
