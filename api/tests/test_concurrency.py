"""Ticket changes are serialised per Ticket: a change waits for a concurrent change to the
same Ticket to commit, then applies its rules to the Ticket as it now is."""

import threading
import time
from contextlib import contextmanager

from sqlalchemy import text

from tests.test_status import change_status, me, promote, ticket_in


@contextmanager
def concurrent_change(engine, number):
    """Hold the Ticket's row lock in another transaction, as a concurrent request would.
    Yields the connection so the caller can change the Ticket before it commits."""
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SELECT 1 FROM tickets WHERE number = :n FOR UPDATE"), {"n": number})
        yield conn


def in_background(request):
    result = {}
    thread = threading.Thread(target=lambda: result.setdefault("response", request()))
    thread.start()
    time.sleep(0.5)
    assert thread.is_alive(), "the request should wait for the concurrent change"
    return thread, result


def test_requester_comment_racing_a_close_does_not_reopen_it(
    sign_up, agent_client, migrated_engine
):
    alice = sign_up("alice@example.com")
    number = ticket_in("resolved", alice, agent_client)

    with concurrent_change(migrated_engine, number) as conn:
        thread, result = in_background(lambda: alice.post(f"/api/tickets/{number}/comments", json={"body": "Still broken"}))
        conn.execute(text("UPDATE tickets SET status = 'closed' WHERE number = :n"), {"n": number})
    thread.join(timeout=10)

    assert result["response"].status_code == 409, result["response"].text
    assert alice.get(f"/api/tickets/{number}").json()["status"] == "closed"


def test_start_progress_racing_an_unassign_keeps_an_assignee(
    sign_up, agent_client, migrated_engine
):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = ticket_in("open", alice, agent_client)
    agent_client.post(f"/api/tickets/{number}/assignee", json={"assignee_id": me(bob)["id"]})

    with concurrent_change(migrated_engine, number) as conn:
        thread, result = in_background(lambda: change_status(bob, number, "in_progress"))
        conn.execute(text("UPDATE tickets SET assignee_id = NULL WHERE number = :n"), {"n": number})
    thread.join(timeout=10)

    assert result["response"].status_code == 200, result["response"].text
    ticket = alice.get(f"/api/tickets/{number}").json()
    assert ticket["status"] == "in_progress"
    assert ticket["assignee"] is not None


def test_offboarding_racing_a_resolve_leaves_the_ticket_resolved(
    sign_up, agent_client, migrated_engine
):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    number = ticket_in("open", alice, agent_client)
    assert change_status(bob, number, "in_progress").status_code == 200

    bob_id = me(bob)["id"]

    with concurrent_change(migrated_engine, number) as conn:
        thread, result = in_background(
            lambda: agent_client.patch(f"/api/users/{bob_id}", json={"deactivated": True})
        )
        conn.execute(text("UPDATE tickets SET status = 'resolved' WHERE number = :n"), {"n": number})
    thread.join(timeout=10)

    assert result["response"].status_code == 200, result["response"].text
    ticket = alice.get(f"/api/tickets/{number}").json()
    assert (ticket["status"], ticket["assignee"]) == ("resolved", None)
