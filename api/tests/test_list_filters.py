from tests.test_assignment import assign
from tests.test_status import change_status, me, promote
from tests.test_tickets import raise_ticket


def listed(client, **params):
    response = client.get("/api/tickets", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def numbers(page):
    return [t["number"] for t in page["items"]]


def test_filter_by_status(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    open_one = raise_ticket(alice)["number"]
    resolved = raise_ticket(alice)["number"]
    change_status(agent_client, resolved, "resolved")

    page = listed(alice, status="resolved")

    assert numbers(page) == [resolved]
    assert page["total"] == 1
    assert numbers(listed(alice, status="open")) == [open_one]


def test_filter_by_priority(sign_up):
    alice = sign_up("alice@example.com")
    raise_ticket(alice, priority="low")
    urgent = raise_ticket(alice, priority="urgent")["number"]

    assert numbers(listed(alice, priority="urgent")) == [urgent]


def test_search_matches_case_insensitive_title_substring(sign_up):
    alice = sign_up("alice@example.com")
    vpn = raise_ticket(alice, title="VPN keeps dropping")["number"]
    raise_ticket(alice, title="Printer jammed")
    percent = raise_ticket(alice, title="Disk 100% full")["number"]

    assert numbers(listed(alice, q="vpn")) == [vpn]
    assert numbers(listed(alice, q="% F")) == [percent]
    assert numbers(listed(alice, q="_")) == []


def test_agent_filters_by_assignee_me_none_or_id(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    bob = promote(agent_client, sign_up("bob@example.com"))
    mine, bobs, unassigned = (raise_ticket(alice)["number"] for _ in range(3))
    assign(agent_client, mine, me(agent_client)["id"])
    assign(agent_client, bobs, me(bob)["id"])

    assert numbers(listed(agent_client, assignee="me")) == [mine]
    assert numbers(listed(bob, assignee="me")) == [bobs]
    assert numbers(listed(agent_client, assignee="none")) == [unassigned]
    assert numbers(listed(agent_client, assignee=str(me(bob)["id"]))) == [bobs]


def test_unrecognised_assignee_filter_is_rejected(agent_client):
    response = agent_client.get("/api/tickets", params={"assignee": "someone"})

    assert response.status_code == 422


def test_filters_combine_and_total_and_pages_reflect_the_filtered_set(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    matching = [
        raise_ticket(alice, title=f"VPN outage {i}", priority="high")["number"] for i in range(3)
    ]
    raise_ticket(alice, title="VPN slow", priority="low")
    raise_ticket(alice, title="Printer", priority="high")
    resolved = raise_ticket(alice, title="VPN fixed", priority="high")["number"]
    change_status(agent_client, resolved, "resolved")
    filters = {"status": "open", "priority": "high", "q": "vpn", "assignee": "none"}

    first = listed(agent_client, page=1, page_size=2, **filters)
    second = listed(agent_client, page=2, page_size=2, **filters)

    assert (first["total"], second["total"]) == (3, 3)
    assert numbers(first) + numbers(second) == matching[::-1]


def test_customer_never_sees_other_users_tickets_whatever_the_filters(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    carol = sign_up("carol@example.com")
    mine = raise_ticket(alice, title="Shared title")["number"]
    raise_ticket(carol, title="Shared title")
    raise_ticket(agent_client, title="Shared title")

    for filters in ({}, {"q": "shared"}, {"status": "open"}, {"assignee": "none"}):
        page = listed(alice, **filters)
        assert (numbers(page), page["total"]) == ([mine], 1)
