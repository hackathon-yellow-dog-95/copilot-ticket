from tests.test_comments import add_comment
from tests.test_tickets import raise_ticket


def me(client):
    return client.get("/api/auth/me").json()


def change_status(client, number, status):
    return client.post(f"/api/tickets/{number}/status", json={"status": status})


def events(client, number):
    return [e for e in client.get(f"/api/tickets/{number}/timeline").json() if e["type"] == "event"]


def test_agent_status_change_is_recorded_as_a_ticket_event(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    agent = me(agent_client)

    response = change_status(agent_client, number, "resolved")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "resolved"
    [event] = events(alice, number)
    assert event["kind"] == "status"
    assert event["old_value"] == "open"
    assert event["new_value"] == "resolved"
    assert event["actor"] == {"id": agent["id"], "display_name": agent["display_name"]}
    assert event["created_at"] == response.json()["updated_at"]


STATUSES = ["open", "in_progress", "resolved", "closed"]
NON_CLOSED = ["open", "in_progress", "resolved"]


def ticket_in(status, requester, agent_client):
    """A Ticket raised by `requester`, moved to `status` by the seeded Agent."""
    number = raise_ticket(requester)["number"]
    if status != "open":
        assert change_status(agent_client, number, status).status_code == 200
    return number


def promote(agent_client, client):
    agent_client.patch(f"/api/users/{me(client)['id']}", json={"role": "agent"})
    return client


REQUESTER_CUSTOMER_ALLOWED = {("resolved", "open"), *((s, "closed") for s in NON_CLOSED)}


def test_requester_customer_may_only_reopen_or_close(sign_up, agent_client):
    """Reopening from anything but Resolved is an invalid transition (409); setting
    In Progress or Resolved is never allowed for a Customer (403)."""
    alice = sign_up("alice@example.com")
    for current in NON_CLOSED:
        for target in STATUSES:
            number = ticket_in(current, alice, agent_client)
            response = change_status(alice, number, target)
            if (current, target) in REQUESTER_CUSTOMER_ALLOWED:
                assert response.status_code == 200, (current, target, response.text)
                assert response.json()["status"] == target
                assert events(alice, number)[-1]["actor"]["id"] == me(alice)["id"]
            else:
                expected = 409 if target == "open" else 403
                assert response.status_code == expected, (current, target, response.text)
                assert alice.get(f"/api/tickets/{number}").json()["status"] == current


def test_customer_who_is_not_the_requester_gets_404(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    for current in NON_CLOSED:
        number = ticket_in(current, alice, agent_client)
        assert change_status(bob, number, "closed").status_code == 404


def test_agent_may_set_any_status_on_a_non_closed_ticket(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    for current in NON_CLOSED:
        for target in STATUSES:
            number = ticket_in(current, alice, agent_client)
            response = change_status(agent_client, number, target)
            assert response.status_code == 200, (current, target, response.text)
            assert response.json()["status"] == target


def test_agent_who_is_the_requester_has_both_sets_of_rights(sign_up, agent_client):
    bob = promote(agent_client, sign_up("bob@example.com"))
    for current in NON_CLOSED:
        for target in STATUSES:
            number = ticket_in(current, bob, agent_client)
            response = change_status(bob, number, target)
            assert response.status_code == 200, (current, target, response.text)
            assert response.json()["status"] == target


def test_closed_is_terminal_for_everyone(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = ticket_in("closed", alice, agent_client)
    own = ticket_in("closed", bob, agent_client)

    for target in STATUSES:
        assert change_status(alice, number, target).status_code == 409
        assert change_status(agent_client, number, target).status_code == 409
        assert change_status(bob, own, target).status_code == 409
    assert alice.get(f"/api/tickets/{number}").json()["status"] == "closed"
    assert len(events(alice, number)) == 1


def test_setting_the_current_status_records_no_ticket_event(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("resolved", alice, agent_client)

    assert change_status(agent_client, number, "resolved").status_code == 200
    assert len(events(alice, number)) == 1


def test_unknown_status_is_rejected(sign_up, agent_client):
    number = raise_ticket(sign_up("alice@example.com"))["number"]
    assert change_status(agent_client, number, "done").status_code == 422


def test_status_change_requires_sign_in(client):
    assert change_status(client, 1, "closed").status_code == 401


def test_moving_unassigned_ticket_to_in_progress_assigns_the_acting_agent(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    agent = me(agent_client)
    agent_ref = {"id": agent["id"], "display_name": agent["display_name"]}

    response = change_status(agent_client, number, "in_progress")

    assert response.status_code == 200, response.text
    assert response.json()["assignee"] == agent_ref
    status_event, assignee_event = events(alice, number)
    assert (status_event["kind"], status_event["old_value"], status_event["new_value"]) == (
        "status", "open", "in_progress"
    )
    assert assignee_event["kind"] == "assignee"
    assert assignee_event["old_value"] is None
    assert assignee_event["new_value"] == agent_ref
    assert assignee_event["actor"] == agent_ref


def test_moving_assigned_ticket_to_in_progress_keeps_its_assignee(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com", display_name="Bob"))
    number = ticket_in("in_progress", alice, agent_client)
    change_status(agent_client, number, "open")

    response = change_status(bob, number, "in_progress")

    assert response.json()["assignee"]["id"] == me(agent_client)["id"]
    assert [e["kind"] for e in events(alice, number)] == ["status", "assignee", "status", "status"]


def test_closed_ticket_refuses_comments(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("closed", alice, agent_client)

    assert alice.post(f"/api/tickets/{number}/comments", json={"body": "hi"}).status_code == 409
    assert agent_client.post(f"/api/tickets/{number}/comments", json={"body": "hi"}).status_code == 409
    assert [e["type"] for e in alice.get(f"/api/tickets/{number}/timeline").json()] == ["event"]


def test_requester_comment_reopens_a_resolved_ticket(sign_up, agent_client):
    alice = sign_up("alice@example.com", display_name="Alice")
    number = ticket_in("resolved", alice, agent_client)

    add_comment(alice, number, "Still broken")

    assert alice.get(f"/api/tickets/{number}").json()["status"] == "open"
    timeline = alice.get(f"/api/tickets/{number}/timeline").json()
    assert [e["type"] for e in timeline] == ["event", "comment", "event"]
    reopen = timeline[-1]
    assert (reopen["kind"], reopen["old_value"], reopen["new_value"]) == ("status", "resolved", "open")
    assert reopen["actor"] == {"id": me(alice)["id"], "display_name": "Alice"}


def test_agent_comment_leaves_a_resolved_ticket_resolved(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = ticket_in("resolved", alice, agent_client)

    add_comment(agent_client, number, "Glad it's fixed")

    assert alice.get(f"/api/tickets/{number}").json()["status"] == "resolved"
    assert len(events(alice, number)) == 1


def test_requester_comment_on_other_statuses_changes_nothing(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    for current in ["open", "in_progress"]:
        number = ticket_in(current, alice, agent_client)
        before = events(alice, number)
        add_comment(alice, number)
        assert alice.get(f"/api/tickets/{number}").json()["status"] == current
        assert events(alice, number) == before


def test_timeline_merges_comments_and_ticket_events_chronologically(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    add_comment(alice, number, "first")
    change_status(agent_client, number, "resolved")
    add_comment(agent_client, number, "second")
    change_status(alice, number, "closed")

    timeline = alice.get(f"/api/tickets/{number}/timeline").json()
    assert [e.get("body") or e["new_value"] for e in timeline] == [
        "first", "resolved", "second", "closed"
    ]
    assert [e["created_at"] for e in timeline] == sorted(e["created_at"] for e in timeline)
