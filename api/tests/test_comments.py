from tests.test_tickets import raise_ticket


def add_comment(client, number, body="Have you tried turning it off and on?"):
    response = client.post(f"/api/tickets/{number}/comments", json={"body": body})
    assert response.status_code == 201, response.text
    return response.json()


def test_requester_comments_and_it_shows_author_and_timestamp(sign_up):
    alice = sign_up("alice@example.com", display_name="Alice")
    alice_id = alice.get("/api/auth/me").json()["id"]
    number = raise_ticket(alice)["number"]

    response = alice.post(f"/api/tickets/{number}/comments", json={"body": "Still smoking"})

    assert response.status_code == 201, response.text
    comment = response.json()
    assert comment["type"] == "comment"
    assert comment["body"] == "Still smoking"
    assert comment["author"] == {"id": alice_id, "display_name": "Alice"}
    assert comment["created_at"]
    assert alice.get(f"/api/tickets/{number}/timeline").json() == [comment]


def test_any_agent_can_comment_on_any_ticket(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    comment = add_comment(agent_client, number, "Looking into it")

    assert comment["author"]["display_name"] == "Seed Agent"
    assert alice.get(f"/api/tickets/{number}/timeline").json() == [comment]


def test_customer_who_is_not_the_requester_gets_404(sign_up):
    alice = sign_up("alice@example.com")
    bob = sign_up("bob@example.com")
    number = raise_ticket(alice)["number"]

    commented = bob.post(f"/api/tickets/{number}/comments", json={"body": "Me too"})
    timeline = bob.get(f"/api/tickets/{number}/timeline")

    assert commented.status_code == 404
    assert timeline.status_code == 404
    assert alice.get(f"/api/tickets/{number}/timeline").json() == []


def test_timeline_lists_comments_in_chronological_order(sign_up, agent_client):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    add_comment(alice, number, "first")
    add_comment(agent_client, number, "second")
    add_comment(alice, number, "third")

    timeline = agent_client.get(f"/api/tickets/{number}/timeline").json()
    assert [entry["body"] for entry in timeline] == ["first", "second", "third"]
    assert [e["created_at"] for e in timeline] == sorted(e["created_at"] for e in timeline)


def test_timeline_only_holds_that_tickets_comments(sign_up):
    alice = sign_up("alice@example.com")
    first = raise_ticket(alice)["number"]
    second = raise_ticket(alice)["number"]

    add_comment(alice, first, "on first")
    add_comment(alice, second, "on second")

    assert [e["body"] for e in alice.get(f"/api/tickets/{first}/timeline").json()] == ["on first"]


def test_comment_bumps_ticket_last_updated(sign_up):
    alice = sign_up("alice@example.com")
    raised = raise_ticket(alice)

    comment = add_comment(alice, raised["number"])

    updated = alice.get(f"/api/tickets/{raised['number']}").json()
    assert updated["updated_at"] == comment["created_at"]
    assert updated["updated_at"] > raised["updated_at"]


def test_comments_are_immutable(sign_up):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]
    comment_id = add_comment(alice, number)["id"]
    url = f"/api/tickets/{number}/comments/{comment_id}"

    assert alice.patch(url, json={"body": "edited"}).status_code in (404, 405)
    assert alice.put(url, json={"body": "edited"}).status_code in (404, 405)
    assert alice.delete(url).status_code in (404, 405)
    assert alice.delete(f"/api/tickets/{number}/comments").status_code == 405
    paths = alice.get("/api/openapi.json").json()["paths"]
    comment_methods = {
        method
        for path, ops in paths.items()
        if "/comments" in path
        for method in ops
    }
    assert comment_methods == {"post"}


def test_comment_body_is_required(sign_up):
    alice = sign_up("alice@example.com")
    number = raise_ticket(alice)["number"]

    for body in ({"body": "   "}, {"body": ""}, {}):
        assert alice.post(f"/api/tickets/{number}/comments", json=body).status_code == 422, body
    assert alice.get(f"/api/tickets/{number}/timeline").json() == []


def test_comments_require_sign_in(client):
    assert client.post("/api/tickets/1/comments", json={"body": "hi"}).status_code == 401
    assert client.get("/api/tickets/1/timeline").status_code == 401
