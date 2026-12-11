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
