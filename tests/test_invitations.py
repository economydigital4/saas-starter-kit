"""Invitation lifecycle: create, accept, mismatched email, revoke, multi-org."""

from __future__ import annotations


def _slug_of(client, headers):
    return client.get("/api/orgs", headers=headers).json()[0]["slug"]


def test_invitation_accept_grants_membership(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)

    inv = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner,
        json={"email": "new@acme.com", "role": "member"},
    )
    assert inv.status_code == 201
    token = inv.json()["token"]

    invitee = register(client, "new@acme.com", full_name="New Person")
    accept = client.post(
        "/api/invitations/accept", headers=invitee, json={"token": token}
    )
    assert accept.status_code == 200
    assert accept.json()["slug"] == slug

    # The invitee now belongs to two orgs: their own bootstrap org and Acme.
    orgs = client.get("/api/orgs", headers=invitee).json()
    assert slug in {o["slug"] for o in orgs}


def test_invitation_email_must_match(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    inv = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner,
        json={"email": "intended@acme.com", "role": "member"},
    )
    token = inv.json()["token"]

    attacker = register(client, "attacker@evil.com")
    resp = client.post(
        "/api/invitations/accept", headers=attacker, json={"token": token}
    )
    assert resp.status_code == 400


def test_invalid_token_rejected(client, register):
    user = register(client, "user@acme.com")
    resp = client.post(
        "/api/invitations/accept", headers=user, json={"token": "does-not-exist"}
    )
    assert resp.status_code == 400


def test_revoked_invitation_cannot_be_accepted(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    inv = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner,
        json={"email": "new@acme.com", "role": "member"},
    ).json()

    revoke = client.delete(
        f"/api/orgs/{slug}/invitations/{inv['id']}", headers=owner
    )
    assert revoke.status_code == 200

    invitee = register(client, "new@acme.com")
    resp = client.post(
        "/api/invitations/accept", headers=invitee, json={"token": inv["token"]}
    )
    assert resp.status_code == 400


def test_reinviting_reissues_token(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    first = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner,
        json={"email": "new@acme.com", "role": "member"},
    ).json()
    second = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner,
        json={"email": "new@acme.com", "role": "admin"},
    ).json()
    assert first["id"] == second["id"]
    assert first["token"] != second["token"]
    assert second["role"] == "admin"
