import os

import pytest

# Always the throwaway test database: the harness drops and recreates its schema.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://ticketing:ticketing@localhost:55432/ticketing_test",
)
os.environ.setdefault("JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("SEED_AGENT_EMAIL", "agent@example.com")
os.environ.setdefault("SEED_AGENT_PASSWORD", "agent-password")
os.environ.setdefault("SEED_AGENT_DISPLAY_NAME", "Seed Agent")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session")
def migrated_engine():
    """Drop everything, then build the schema from scratch with Alembic migrations."""
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config(os.path.join(API_DIR, "alembic.ini")), "head")
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def _isolate(migrated_engine):
    """Empty every table (and reset identities) after each test."""
    yield
    with migrated_engine.begin() as conn:
        tables = conn.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
            )
        ).scalars().all()
        if tables:
            names = ", ".join(f'"{t}"' for t in tables)
            conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client(migrated_engine):
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def sign_up(migrated_engine):
    """Factory: register a new Customer and return a TestClient signed in as them."""
    from app.main import app

    clients = []

    def _sign_up(email, display_name="Customer", password="customer-password"):
        c = TestClient(app)
        clients.append(c)
        registered = c.post(
            "/api/auth/register",
            json={"email": email, "display_name": display_name, "password": password},
        )
        assert registered.status_code == 201, registered.text
        signed_in = c.post("/api/auth/login", json={"email": email, "password": password})
        assert signed_in.status_code == 200, signed_in.text
        return c

    yield _sign_up
    for c in clients:
        c.close()


@pytest.fixture
def agent_client(client):
    """The `client` fixture signed in as the seeded first Agent."""
    signed_in = client.post(
        "/api/auth/login",
        json={
            "email": os.environ["SEED_AGENT_EMAIL"],
            "password": os.environ["SEED_AGENT_PASSWORD"],
        },
    )
    assert signed_in.status_code == 200, signed_in.text
    return client
