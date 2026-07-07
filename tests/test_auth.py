"""Authentication: registration, login, token validation, /me."""

from __future__ import annotations


def test_register_returns_token_and_bootstraps_org(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "email": "founder@example.com",
            "full_name": "Founder Person",
            "password": "Password123!",
            "organization_name": "My Startup",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    assert token

    headers = {"Authorization": f"Bearer {token}"}
    orgs = client.get("/api/orgs", headers=headers).json()
    assert len(orgs) == 1
    assert orgs[0]["name"] == "My Startup"
    assert orgs[0]["role"] == "owner"


def test_register_duplicate_email_conflicts(client, register):
    register(client, "dupe@example.com")
    resp = client.post(
        "/api/auth/register",
        json={
            "email": "dupe@example.com",
            "full_name": "Someone Else",
            "password": "Password123!",
        },
    )
    assert resp.status_code == 409


def test_register_rejects_short_password(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "x@example.com", "full_name": "X", "password": "short"},
    )
    assert resp.status_code == 422


def test_login_success_and_me(client, register):
    register(client, "user@example.com", full_name="Real User")
    resp = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "Password123!"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"
    assert me.json()["full_name"] == "Real User"


def test_login_wrong_password_rejected(client, register):
    register(client, "user@example.com")
    resp = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword1"},
    )
    assert resp.status_code == 401


def test_login_unknown_email_rejected(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "ghost@example.com", "password": "Password123!"},
    )
    assert resp.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/orgs").status_code == 401


def test_tampered_token_rejected(client, register):
    headers = register(client, "user@example.com")
    bad = headers["Authorization"] + "tampered"
    assert client.get("/api/auth/me", headers={"Authorization": bad}).status_code == 401
