def user_id(client):
    return client.get("/api/auth/me").json()["id"]


def test_agents_list_all_users_with_role_and_deactivated_state(agent_client, sign_up):
    sign_up("ada@example.com", display_name="Ada")

    response = agent_client.get("/api/users")

    assert response.status_code == 200
    users = {u["email"]: u for u in response.json()}
    assert users["agent@example.com"]["role"] == "agent"
    assert users["agent@example.com"]["deactivated"] is False
    assert users["ada@example.com"]["role"] == "customer"
    assert users["ada@example.com"]["display_name"] == "Ada"
    assert users["ada@example.com"]["deactivated"] is False


def test_customers_cannot_use_users_endpoints(client, sign_up):
    customer = sign_up("ada@example.com")
    other = sign_up("bob@example.com")

    assert customer.get("/api/users").status_code == 403
    patched = customer.patch(f"/api/users/{user_id(other)}", json={"role": "agent"})
    assert patched.status_code == 403
    assert customer.get("/api/auth/me").json()["role"] == "customer"


def test_signed_out_visitors_cannot_list_users(client):
    assert client.get("/api/users").status_code == 401


def test_promoted_customer_gains_agent_rights_immediately(agent_client, sign_up):
    ada = sign_up("ada@example.com")

    response = agent_client.patch(f"/api/users/{user_id(ada)}", json={"role": "agent"})

    assert response.status_code == 200
    assert response.json()["role"] == "agent"
    assert ada.get("/api/users").status_code == 200


def test_demoted_agent_loses_agent_rights_on_existing_session(agent_client, sign_up):
    ada = sign_up("ada@example.com")
    agent_client.patch(f"/api/users/{user_id(ada)}", json={"role": "agent"})
    assert ada.get("/api/users").status_code == 200

    response = agent_client.patch(f"/api/users/{user_id(ada)}", json={"role": "customer"})

    assert response.status_code == 200
    assert response.json()["role"] == "customer"
    assert ada.get("/api/users").status_code == 403
    assert ada.get("/api/auth/me").json()["role"] == "customer"


def test_agents_cannot_demote_themselves(agent_client):
    me = user_id(agent_client)

    response = agent_client.patch(f"/api/users/{me}", json={"role": "customer"})

    assert response.status_code == 409
    assert agent_client.get("/api/auth/me").json()["role"] == "agent"


def test_changing_an_unknown_user_is_not_found(agent_client):
    assert agent_client.patch("/api/users/9999", json={"role": "agent"}).status_code == 404


def test_deactivated_user_loses_existing_session_and_cannot_sign_in(agent_client, sign_up):
    ada = sign_up("ada@example.com", password="ada-password")

    response = agent_client.patch(f"/api/users/{user_id(ada)}", json={"deactivated": True})

    assert response.status_code == 200
    assert response.json()["deactivated"] is True
    assert ada.get("/api/auth/me").status_code == 401
    refused = ada.post("/api/auth/login", json={"email": "ada@example.com", "password": "ada-password"})
    assert refused.status_code == 401
    assert refused.json()["detail"] == "Invalid email or password"
    listed = {u["email"]: u for u in agent_client.get("/api/users").json()}
    assert listed["ada@example.com"]["deactivated"] is True


def test_reactivated_user_can_sign_in_again(agent_client, sign_up):
    ada = sign_up("ada@example.com", password="ada-password")
    ada_id = user_id(ada)
    agent_client.patch(f"/api/users/{ada_id}", json={"deactivated": True})

    response = agent_client.patch(f"/api/users/{ada_id}", json={"deactivated": False})

    assert response.status_code == 200
    assert response.json()["deactivated"] is False
    signed_in = ada.post("/api/auth/login", json={"email": "ada@example.com", "password": "ada-password"})
    assert signed_in.status_code == 200


def test_agents_cannot_deactivate_themselves(agent_client):
    me = user_id(agent_client)

    response = agent_client.patch(f"/api/users/{me}", json={"deactivated": True})

    assert response.status_code == 409
    assert agent_client.get("/api/auth/me").status_code == 200


def test_users_cannot_be_deleted(agent_client, sign_up):
    ada = sign_up("ada@example.com")

    response = agent_client.delete(f"/api/users/{user_id(ada)}")

    assert response.status_code == 405
    assert ada.get("/api/auth/me").status_code == 200
