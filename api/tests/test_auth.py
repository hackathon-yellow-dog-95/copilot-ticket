from datetime import UTC, datetime, timedelta

import time_machine


def register(client, email="ada@example.com", password="correct-horse", display_name="Ada", **extra):
    return client.post(
        "/api/auth/register",
        json={"email": email, "display_name": display_name, "password": password, **extra},
    )


def test_registering_creates_a_customer(client):
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert body["display_name"] == "Ada"
    assert body["role"] == "customer"
    assert "password" not in body and "password_hash" not in body


def test_self_registering_as_an_agent_still_yields_a_customer(client):
    response = register(client, role="agent")

    assert response.status_code == 201
    assert response.json()["role"] == "customer"


def test_emails_are_unique_case_insensitively(client):
    assert register(client, email="ada@example.com").status_code == 201

    response = register(client, email="ADA@Example.COM")

    assert response.status_code == 409


def login(client, email="ada@example.com", password="correct-horse"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_signing_in_sets_a_session_cookie_and_identifies_the_user(client):
    register(client)

    response = login(client, email="Ada@Example.com")

    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"]
    assert set_cookie.startswith("session=")
    assert "HttpOnly" in set_cookie
    assert "SameSite=strict" in set_cookie
    assert "Max-Age=28800" in set_cookie
    assert "Path=/" in set_cookie

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.com"
    assert me.json()["display_name"] == "Ada"
    assert me.json()["role"] == "customer"


def test_wrong_credentials_give_one_generic_error_whether_or_not_the_email_exists(client):
    register(client)

    wrong_password = login(client, password="not-the-password")
    unknown_email = login(client, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert "set-cookie" not in wrong_password.headers
    assert client.get("/api/auth/me").status_code == 401


def test_requests_without_a_session_are_unauthorised(client):
    assert client.get("/api/auth/me").status_code == 401


def test_a_tampered_session_cookie_is_rejected(client):
    register(client)
    login(client)
    token = client.cookies["session"]
    client.cookies.set("session", token[:-2] + ("aa" if not token.endswith("aa") else "bb"))

    assert client.get("/api/auth/me").status_code == 401


def test_signing_out_clears_the_session(client):
    register(client)
    login(client)

    response = client.post("/api/auth/logout")

    assert response.status_code == 204
    assert 'session=""' in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert client.get("/api/auth/me").status_code == 401


def test_the_session_expires_after_eight_hours(client):
    register(client)
    signed_in_at = datetime.now(UTC)
    with time_machine.travel(signed_in_at, tick=False):
        login(client)
    token = client.cookies["session"]

    # Re-send the cookie explicitly so the server, not the client's cookie jar, decides expiry.
    with time_machine.travel(signed_in_at + timedelta(hours=7, minutes=59), tick=False):
        client.cookies.set("session", token)
        assert client.get("/api/auth/me").status_code == 200

    with time_machine.travel(signed_in_at + timedelta(hours=8, seconds=1), tick=False):
        client.cookies.set("session", token)
        assert client.get("/api/auth/me").status_code == 401


def test_signed_in_users_each_see_their_own_identity_and_role(agent_client, sign_up):
    customer = sign_up("grace@example.com", display_name="Grace")

    assert customer.get("/api/auth/me").json()["role"] == "customer"
    assert customer.get("/api/auth/me").json()["email"] == "grace@example.com"
    assert agent_client.get("/api/auth/me").json()["role"] == "agent"
    assert agent_client.get("/api/auth/me").json()["email"] == "agent@example.com"
