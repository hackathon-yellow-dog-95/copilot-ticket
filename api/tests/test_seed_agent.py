import pytest
from fastapi.testclient import TestClient

from app.config import get_settings


@pytest.fixture
def start_api(monkeypatch):
    """Start (or restart) the API with the given seed environment, as a container restart would."""

    def start(**env):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        get_settings.cache_clear()
        from app.main import app

        with TestClient(app) as client:
            return client

    yield start
    get_settings.cache_clear()


def sign_in(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_startup_seeds_the_first_agent_from_the_environment(start_api):
    client = start_api(
        SEED_AGENT_EMAIL="first.agent@example.com",
        SEED_AGENT_PASSWORD="first-agent-password",
        SEED_AGENT_DISPLAY_NAME="First Agent",
    )

    assert sign_in(client, "first.agent@example.com", "first-agent-password").status_code == 200
    me = client.get("/api/auth/me").json()
    assert me["role"] == "agent"
    assert me["display_name"] == "First Agent"


def test_restarting_neither_duplicates_the_agent_nor_resets_its_password(start_api):
    start_api(SEED_AGENT_EMAIL="first.agent@example.com", SEED_AGENT_PASSWORD="original-password")

    # The operator later changes the seed variables (here even the email's case) and restarts.
    client = start_api(
        SEED_AGENT_EMAIL="First.Agent@Example.com", SEED_AGENT_PASSWORD="new-env-password"
    )

    assert sign_in(client, "first.agent@example.com", "original-password").status_code == 200
    assert client.get("/api/auth/me").json()["role"] == "agent"
    assert sign_in(client, "first.agent@example.com", "new-env-password").status_code == 401
