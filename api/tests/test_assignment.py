from tests.test_status import events, me, promote, ticket_in
from tests.test_tickets import raise_ticket


def assign(client, number, assignee_id):
    return client.post(f"/api/tickets/{number}/assignee", json={"assignee_id": assignee_id})


def test_agent_assigns_ticket_to_themselves_without_changing_status(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    agent = me(agent_client)

    response = assign(agent_client, number, agent["id"])

    assert response.status_code == 200, response.text
    assert response.json()["assignee"] == {"id": agent["id"], "display_name": agent["display_name"]}
    assert response.json()["status"] == "open"
    [event] = events(alice, number)
    assert event["kind"] == "assignee"
    assert event["old_value"] is None
    assert event["new_value"]["id"] == agent["id"]
    assert event["actor"]["id"] == agent["id"]


def test_agent_reassigns_in_progress_ticket_to_another_agent_keeping_status(
    sign_up, agent_client
):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = ticket_in("in_progress", alice, agent_client)

    response = assign(agent_client, number, me(bob)["id"])

    assert response.status_code == 200, response.text
    assert response.json()["assignee"]["id"] == me(bob)["id"]
    assert response.json()["status"] == "in_progress"
    last = events(alice, number)[-1]
    assert (last["kind"], last["old_value"]["id"], last["new_value"]["id"]) == (
        "assignee", me(agent_client)["id"], me(bob)["id"]
    )


def test_unassigning_an_open_ticket_keeps_it_open(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    assign(agent_client, number, me(agent_client)["id"])

    response = assign(agent_client, number, None)

    assert response.status_code == 200, response.text
    assert response.json()["assignee"] is None
    assert response.json()["status"] == "open"
    assert [(e["kind"], e["new_value"]) for e in events(alice, number)][-1] == ("assignee", None)


def test_unassigning_an_in_progress_ticket_moves_it_to_open(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("in_progress", alice, agent_client)
    before = len(events(alice, number))

    response = assign(agent_client, number, None)

    assert response.status_code == 200, response.text
    assert response.json()["assignee"] is None
    assert response.json()["status"] == "open"
    unassigned, reopened = events(alice, number)[before:]
    assert (unassigned["kind"], unassigned["old_value"]["id"], unassigned["new_value"]) == (
        "assignee", me(agent_client)["id"], None
    )
    assert (reopened["kind"], reopened["old_value"], reopened["new_value"]) == (
        "status", "in_progress", "open"
    )


def test_assigning_to_a_customer_deactivated_or_unknown_user_is_refused(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    bob_id = me(bob)["id"]
    agent_client.patch(f"/api/users/{bob_id}", json={"deactivated": True})
    number = raise_ticket(alice)["number"]

    for assignee_id in (me(alice)["id"], bob_id, 999999):
        response = assign(agent_client, number, assignee_id)
        assert response.status_code == 422, (assignee_id, response.text)
    assert agent_client.get(f"/api/tickets/{number}").json()["assignee"] is None
    assert events(agent_client, number) == []


def test_customers_cannot_assign_or_unassign(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    agent_id = me(agent_client)["id"]
    number = ticket_in("in_progress", alice, agent_client)

    assert assign(alice, number, agent_id).status_code == 403
    assert assign(alice, number, None).status_code == 403
    assert assign(bob, number, None).status_code == 404
    assert agent_client.get(f"/api/tickets/{number}").json()["assignee"]["id"] == agent_id


def test_closed_tickets_reject_assignment_changes(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    agent_id = me(agent_client)["id"]
    unassigned = ticket_in("closed", alice, agent_client)
    assigned = ticket_in("in_progress", alice, agent_client)
    assert agent_client.post(
        f"/api/tickets/{assigned}/status", json={"status": "closed"}
    ).status_code == 200

    assert assign(agent_client, unassigned, agent_id).status_code == 409
    assert assign(agent_client, assigned, None).status_code == 409
    assert agent_client.get(f"/api/tickets/{assigned}").json()["assignee"]["id"] == agent_id
