from tests.test_assignment import assign
from tests.test_status import change_status, events, me, promote
from tests.test_tickets import raise_ticket


def ticket(client, number):
    return client.get(f"/api/tickets/{number}").json()


def test_deactivating_an_agent_unassigns_their_open_ticket(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    bob_id = me(bob)["id"]
    number = raise_ticket(alice)["number"]
    assign(agent_client, number, bob_id)

    response = agent_client.patch(f"/api/users/{bob_id}", json={"deactivated": True})

    assert response.status_code == 200, response.text
    assert ticket(alice, number)["assignee"] is None
    assert ticket(alice, number)["status"] == "open"
    last = events(alice, number)[-1]
    assert (last["kind"], last["old_value"]["id"], last["new_value"]) == ("assignee", bob_id, None)
    assert last["actor"]["id"] == me(agent_client)["id"]


def test_deactivating_an_agent_moves_their_in_progress_ticket_to_open(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = raise_ticket(alice)["number"]
    assert change_status(bob, number, "in_progress").status_code == 200

    agent_client.patch(f"/api/users/{me(bob)['id']}", json={"deactivated": True})

    assert ticket(alice, number)["status"] == "open"
    assert ticket(alice, number)["assignee"] is None
    tail = events(alice, number)[-2:]
    assert [(e["kind"], e["actor"]["id"]) for e in tail] == [
        ("assignee", me(agent_client)["id"]),
        ("status", me(agent_client)["id"]),
    ]
    assert (tail[1]["old_value"], tail[1]["new_value"]) == ("in_progress", "open")


def test_deactivating_an_agent_leaves_their_closed_ticket_assigned(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    bob_id = me(bob)["id"]
    number = raise_ticket(alice)["number"]
    assign(agent_client, number, bob_id)
    assert change_status(alice, number, "closed").status_code == 200
    before = events(alice, number)

    agent_client.patch(f"/api/users/{bob_id}", json={"deactivated": True})

    assert ticket(alice, number)["assignee"]["id"] == bob_id
    assert events(alice, number) == before


def test_demoting_an_agent_unassigns_their_non_closed_tickets_only(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    bob_id = me(bob)["id"]
    in_progress = raise_ticket(alice)["number"]
    assert change_status(bob, in_progress, "in_progress").status_code == 200
    closed = raise_ticket(alice)["number"]
    assign(agent_client, closed, bob_id)
    assert change_status(alice, closed, "closed").status_code == 200

    response = agent_client.patch(f"/api/users/{bob_id}", json={"role": "customer"})

    assert response.status_code == 200, response.text
    assert ticket(alice, in_progress)["assignee"] is None
    assert ticket(alice, in_progress)["status"] == "open"
    assert [e["actor"]["id"] for e in events(alice, in_progress)[-2:]] == [me(agent_client)["id"]] * 2
    assert ticket(alice, closed)["assignee"]["id"] == bob_id
