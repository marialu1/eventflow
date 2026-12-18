"""Planner registration and login through the web forms."""
import re


def register(client, email, password="Str0ngPass1", confirm=None, terms="on"):
    return client.post("/planner/register", data={
        "email": email, "password": password, "confirm_password": confirm or password, "terms": terms,
    }, follow_redirects=False)


def test_register_then_login(client):
    r = register(client, "new.planner@example.test")
    assert r.status_code in (302, 303), r.text[:200]
    r = client.post("/planner/login", data={"email": "new.planner@example.test", "password": "Str0ngPass1"}, follow_redirects=False)
    assert r.status_code in (302, 303)


def test_wrong_password_is_refused(client):
    register(client, "second@example.test")
    r = client.post("/planner/login", data={"email": "second@example.test", "password": "WrongPass9"}, follow_redirects=False)
    assert r.status_code == 200  # form shown again, not a redirect


def test_passwords_must_match(client):
    r = register(client, "third@example.test", confirm="Different1Pass")
    assert r.status_code == 200


def test_weak_password_is_refused(client):
    assert register(client, "fourth@example.test", password="abc").status_code == 200


def test_terms_are_required(client):
    assert register(client, "fifth@example.test", terms="").status_code == 200


def test_duplicate_email_is_refused(client):
    assert register(client, "dup@example.test").status_code in (302, 303)
    assert register(client, "dup@example.test").status_code == 200


def test_dashboard_requires_login():
    from fastapi.testclient import TestClient
    from backend.main import app
    r = TestClient(app).get("/planner/dashboard", follow_redirects=False)
    assert r.status_code in (302, 303, 307)
    assert "login" in r.headers.get("location", "")


def test_password_is_not_stored_in_clear():
    from backend.database import SessionLocal
    from backend import models
    db = SessionLocal()
    try:
        p = db.query(models.Planner).filter(models.Planner.email == "new.planner@example.test").first()
        assert p is not None
        stored = getattr(p, "password_hash", None) or getattr(p, "hashed_password", None)
        assert stored and "Str0ngPass1" not in stored
    finally:
        db.close()
