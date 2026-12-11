from tests.test_status import NON_CLOSED, change_status, events, me, promote, ticket_in
from tests.test_tickets import raise_ticket


def edit(client, number, **fields):
    return client.patch(f"/api/tickets/{number}", json=fields)


def test_requester_edits_title_and_description_while_open(sign_up):
    alice = sign_up("alice@example.com")
    ticket = raise_ticket(alice, title="Printr broken", description="It is")

    response = edit(alice, ticket["number"], title="Printer broken", description="Jammed")

    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Printer broken"
    assert response.json()["description"] == "Jammed"
    assert response.json()["updated_at"] > ticket["updated_at"]
    assert alice.get(f"/api/tickets/{ticket['number']}").json()["title"] == "Printer broken"


def test_requester_customer_edit_is_refused_once_ticket_leaves_open(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    for status in ["in_progress", "resolved"]:
        number = ticket_in(status, alice, agent_client)

        response = edit(alice, number, title="Changed")

        assert response.status_code == 403, (status, response.text)
        assert alice.get(f"/api/tickets/{number}").json()["title"] == "Printer on fire"


def test_agent_edits_title_and_description_in_any_non_closed_status(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    for status in NON_CLOSED:
        number = ticket_in(status, alice, agent_client)

        response = edit(agent_client, number, title="Clarified", description="Details")

        assert response.status_code == 200, (status, response.text)
        assert response.json()["title"] == "Clarified"
        assert response.json()["description"] == "Details"


def test_agent_requester_may_edit_their_own_ticket_after_it_leaves_open(sign_up, agent_client):
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = ticket_in("resolved", bob, agent_client)

    assert edit(bob, number, title="Clarified").status_code == 200


def test_customer_changing_priority_is_refused(sign_up):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    response = edit(alice, number, priority="urgent")

    assert response.status_code == 403, response.text
    assert alice.get(f"/api/tickets/{number}").json()["priority"] == "medium"
    assert events(alice, number) == []


def test_agent_priority_change_records_a_priority_ticket_event(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    agent = me(agent_client)

    response = edit(agent_client, number, priority="high")

    assert response.status_code == 200, response.text
    assert response.json()["priority"] == "high"
    [event] = events(alice, number)
    assert event["kind"] == "priority"
    assert event["old_value"] == "medium"
    assert event["new_value"] == "high"
    assert event["actor"] == {"id": agent["id"], "display_name": agent["display_name"]}
    assert event["created_at"] == response.json()["updated_at"]


def test_resubmitting_the_current_priority_records_no_event(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    assert edit(alice, number, title="Same priority", priority="medium").status_code == 200
    assert edit(agent_client, number, priority="medium").status_code == 200
    assert events(alice, number) == []


def test_any_edit_to_a_closed_ticket_gives_409(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("closed", alice, agent_client)

    for client, fields in [
        (agent_client, {"title": "Changed"}),
        (agent_client, {"description": "Changed"}),
        (agent_client, {"priority": "urgent"}),
        (alice, {"title": "Changed"}),
    ]:
        response = edit(client, number, **fields)
        assert response.status_code == 409, (fields, response.text)

    ticket = alice.get(f"/api/tickets/{number}").json()
    assert (ticket["title"], ticket["priority"]) == ("Printer on fire", "medium")


def test_customer_who_is_not_the_requester_gets_404(sign_up):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    number = raise_ticket(alice)["number"]

    assert edit(bob, number, title="Mine now").status_code == 404


def test_an_edit_that_changes_nothing_leaves_the_ticket_untouched(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("in_progress", alice, agent_client)
    before = alice.get(f"/api/tickets/{number}").json()

    for client, fields in [
        (alice, {}),
        (alice, {"title": before["title"], "priority": before["priority"]}),
        (agent_client, {}),
        (agent_client, {"description": before["description"]}),
    ]:
        response = edit(client, number, **fields)
        assert response.status_code == 200, (fields, response.text)
        assert response.json()["updated_at"] == before["updated_at"], fields
