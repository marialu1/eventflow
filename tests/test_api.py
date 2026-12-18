"""Core API behaviour: events, guests, RSVP, validation."""


def make_event(client, **over):
    body = {"name": "Spring Gala", "event_date": "2027-04-10", "venue_name": "Demo Hall", "event_type": "party"}
    body.update(over)
    return client.post("/events/", json=body)


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_create_and_read_event(client):
    r = make_event(client)
    assert r.status_code == 201
    eid = r.json()["id"]
    got = client.get(f"/events/{eid}")
    assert got.status_code == 200 and got.json()["name"] == "Spring Gala"


def test_event_name_cannot_be_blank(client):
    assert make_event(client, name="   ").status_code == 422


def test_event_type_must_be_known(client):
    assert make_event(client, event_type="rave").status_code == 422


def test_missing_event_is_404(client):
    assert client.get("/events/999999").status_code == 404


def test_update_and_delete_event(client):
    eid = make_event(client).json()["id"]
    assert client.put(f"/events/{eid}", json={"name": "Renamed"}).json()["name"] == "Renamed"
    assert client.delete(f"/events/{eid}").status_code == 200
    assert client.get(f"/events/{eid}").status_code == 404


def test_add_guest_and_list(client):
    eid = make_event(client).json()["id"]
    r = client.post(f"/guests/events/{eid}/guests", json={"first_name": "Alex", "last_name": "Rivera", "email": "alex@example.com", "category": "vip"})
    assert r.status_code == 201
    assert r.json()["rsvp_status"] == "pending" and r.json()["rsvp_token"]
    assert [g["first_name"] for g in client.get(f"/guests/events/{eid}/guests").json()] == ["Alex"]


def test_guest_needs_a_name_and_valid_email(client):
    eid = make_event(client).json()["id"]
    assert client.post(f"/guests/events/{eid}/guests", json={"first_name": " "}).status_code == 422
    assert client.post(f"/guests/events/{eid}/guests", json={"first_name": "A", "email": "nope"}).status_code == 422


def test_negative_plus_ones_rejected(client):
    eid = make_event(client).json()["id"]
    assert client.post(f"/guests/events/{eid}/guests", json={"first_name": "A", "plus_ones_allowed": -1}).status_code == 422


def test_guest_can_be_found_by_rsvp_token(client):
    eid = make_event(client).json()["id"]
    g = client.post(f"/guests/events/{eid}/guests", json={"first_name": "Jamie"}).json()
    r = client.get(f"/guests/rsvp/{g['rsvp_token']}")
    assert r.status_code == 200 and r.json()["first_name"] == "Jamie"
    assert client.get("/guests/rsvp/not-a-token").status_code == 404
