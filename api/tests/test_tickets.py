def raise_ticket(client, title="Printer on fire", description="Smoke everywhere", **extra):
    response = client.post(
        "/api/tickets", json={"title": title, "description": description, **extra}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_customer_raises_open_unassigned_medium_ticket_as_requester(sign_up):
    alice = sign_up("alice@example.com", display_name="Alice")
    me = alice.get("/api/auth/me").json()

    response = alice.post(
        "/api/tickets", json={"title": "VPN down", "description": "Cannot connect"}
    )

    assert response.status_code == 201, response.text
    ticket = response.json()
    assert ticket["number"] == 1
    assert ticket["title"] == "VPN down"
    assert ticket["description"] == "Cannot connect"
    assert ticket["status"] == "open"
    assert ticket["priority"] == "medium"
    assert ticket["requester"] == {"id": me["id"], "display_name": "Alice"}
    assert ticket["assignee"] is None
    assert ticket["created_at"] and ticket["updated_at"]


def test_ticket_numbers_are_sequential_and_priority_can_be_chosen(sign_up):
    alice = sign_up("alice@example.com")

    first = raise_ticket(alice)
    second = raise_ticket(alice, priority="urgent")

    assert (first["number"], second["number"]) == (1, 2)
    assert second["priority"] == "urgent"


def test_customer_cannot_raise_a_ticket_for_someone_else(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    alice_id = alice.get("/api/auth/me").json()["id"]
    agent_id = agent_client.get("/api/auth/me").json()["id"]

    ticket = raise_ticket(alice, requester_id=agent_id)

    assert ticket["requester"]["id"] == alice_id


def test_agent_raises_a_ticket_on_behalf_of_an_active_user(sign_up, agent_client):
    alice = sign_up("alice@example.com", display_name="Alice")
    alice_id = alice.get("/api/auth/me").json()["id"]

    ticket = raise_ticket(agent_client, requester_id=alice_id)

    assert ticket["requester"] == {"id": alice_id, "display_name": "Alice"}
    assert alice.get(f"/api/tickets/{ticket['number']}").status_code == 200


def test_agent_is_the_requester_when_none_is_chosen(agent_client):
    agent_id = agent_client.get("/api/auth/me").json()["id"]

    ticket = raise_ticket(agent_client)

    assert ticket["requester"]["id"] == agent_id


def test_agent_cannot_raise_a_ticket_for_a_deactivated_or_unknown_user(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    alice_id = alice.get("/api/auth/me").json()["id"]
    agent_client.patch(f"/api/users/{alice_id}", json={"deactivated": True})

    for requester_id in (alice_id, 9999):
        response = agent_client.post(
            "/api/tickets",
            json={"title": "VPN down", "description": "x", "requester_id": requester_id},
        )
        assert response.status_code == 422, response.text
        assert response.json()["detail"] == "Requester must be an active User"

    assert agent_client.get("/api/tickets").json()["total"] == 0


def test_requester_gets_their_ticket_by_number(sign_up):
    alice = sign_up("alice@example.com")
    raised = raise_ticket(alice, title="Laptop broken")

    response = alice.get(f"/api/tickets/{raised['number']}")

    assert response.status_code == 200
    assert response.json() == raised


def test_customer_gets_404_for_another_users_ticket(sign_up):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    number = raise_ticket(alice)["number"]

    response = bob.get(f"/api/tickets/{number}")

    assert response.status_code == 404
    assert response.json() == bob.get("/api/tickets/999").json()


def test_agent_gets_any_ticket(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    response = agent_client.get(f"/api/tickets/{number}")

    assert response.status_code == 200
    assert response.json()["number"] == number


def test_tickets_require_sign_in(client):
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/tickets/1").status_code == 401
    assert client.post("/api/tickets", json={"title": "t", "description": "d"}).status_code == 401


def numbers(page):
    return [row["number"] for row in page["items"]]


def test_customer_lists_only_their_own_tickets_and_agent_lists_all(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    raise_ticket(alice)
    raise_ticket(bob)
    raise_ticket(alice)

    alice_page = alice.get("/api/tickets").json()
    agent_page = agent_client.get("/api/tickets").json()

    assert (numbers(alice_page), alice_page["total"]) == ([3, 1], 2)
    assert (numbers(agent_page), agent_page["total"]) == ([3, 2, 1], 3)


def test_list_rows_show_triage_fields(sign_up):
    alice = sign_up("alice@example.com", display_name="Alice")
    raised = raise_ticket(alice, title="VPN down", priority="high")

    [row] = alice.get("/api/tickets").json()["items"]

    assert row["number"] == raised["number"]
    assert row["title"] == "VPN down"
    assert row["status"] == "open"
    assert row["priority"] == "high"
    assert row["requester"]["display_name"] == "Alice"
    assert row["assignee"] is None
    assert row["updated_at"] == raised["updated_at"]


def test_list_is_sorted_by_most_recently_updated(sign_up, migrated_engine):
    alice = sign_up("alice@example.com")
    for _ in range(3):
        raise_ticket(alice)
    with migrated_engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE tickets SET updated_at = now() + interval '1 hour' WHERE number = 1"
        )

    assert numbers(alice.get("/api/tickets").json()) == [1, 3, 2]


def test_list_is_paginated_with_total(sign_up):
    alice = sign_up("alice@example.com")
    for _ in range(5):
        raise_ticket(alice)

    first = alice.get("/api/tickets", params={"page": 1, "page_size": 2}).json()
    last = alice.get("/api/tickets", params={"page": 3, "page_size": 2}).json()
    beyond = alice.get("/api/tickets", params={"page": 4, "page_size": 2}).json()

    assert (numbers(first), first["total"]) == ([5, 4], 5)
    assert (numbers(last), last["total"]) == ([1], 5)
    assert (numbers(beyond), beyond["total"]) == ([], 5)


def test_list_rejects_invalid_paging(sign_up):
    alice = sign_up("alice@example.com")

    assert alice.get("/api/tickets", params={"page": 0}).status_code == 422
    assert alice.get("/api/tickets", params={"page_size": 0}).status_code == 422
    assert alice.get("/api/tickets", params={"page_size": 101}).status_code == 422


def test_tickets_cannot_be_deleted(sign_up):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    assert alice.delete(f"/api/tickets/{number}").status_code == 405
    assert alice.get(f"/api/tickets/{number}").status_code == 200


def test_raising_a_ticket_validates_fields(sign_up):
    alice = sign_up("alice@example.com")

    for body in (
        {"title": "  ", "description": "d"},
        {"title": "t", "description": ""},
        {"title": "x" * 201, "description": "d"},
        {"title": "t", "description": "d", "priority": "critical"},
    ):
        assert alice.post("/api/tickets", json=body).status_code == 422, body
    assert alice.get("/api/tickets").json()["total"] == 0
