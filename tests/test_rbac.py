"""Role-based access control enforcement across roles and operations."""

from __future__ import annotations

import pytest


def _slug_of(client, headers):
    return client.get("/api/orgs", headers=headers).json()[0]["slug"]


def _invite_and_join(client, owner_headers, slug, email, role):
    """Owner invites `email` with `role`; a freshly-registered user accepts."""
    inv = client.post(
        f"/api/orgs/{slug}/invitations",
        headers=owner_headers,
        json={"email": email, "role": role},
    )
    assert inv.status_code == 201, inv.text
    token = inv.json()["token"]

    invitee = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": "Invitee", "password": "Password123!"},
    )
    assert invitee.status_code == 201
    invitee_headers = {"Authorization": f"Bearer {invitee.json()['access_token']}"}

    accept = client.post(
        "/api/invitations/accept", headers=invitee_headers, json={"token": token}
    )
    assert accept.status_code == 200, accept.text
    return invitee_headers


@pytest.fixture()
def org(client, register):
    """An organization with owner, admin, and member actors set up."""
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    admin = _invite_and_join(client, owner, slug, "admin@acme.com", "admin")
    member = _invite_and_join(client, owner, slug, "member@acme.com", "member")
    return {"slug": slug, "owner": owner, "admin": admin, "member": member}


def test_member_cannot_create_project(client, org):
    resp = client.post(
        f"/api/orgs/{org['slug']}/projects",
        headers=org["member"],
        json={"name": "Nope", "description": ""},
    )
    assert resp.status_code == 403


def test_admin_can_create_project(client, org):
    resp = client.post(
        f"/api/orgs/{org['slug']}/projects",
        headers=org["admin"],
        json={"name": "Admin Project", "description": ""},
    )
    assert resp.status_code == 201


def test_member_can_read_projects(client, org):
    # Owner creates a project; member should still be able to list/read it.
    client.post(
        f"/api/orgs/{org['slug']}/projects",
        headers=org["owner"],
        json={"name": "Readable", "description": ""},
    )
    resp = client.get(f"/api/orgs/{org['slug']}/projects", headers=org["member"])
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_member_cannot_invite(client, org):
    resp = client.post(
        f"/api/orgs/{org['slug']}/invitations",
        headers=org["member"],
        json={"email": "x@acme.com", "role": "member"},
    )
    assert resp.status_code == 403


def test_admin_cannot_invite_owner(client, org):
    resp = client.post(
        f"/api/orgs/{org['slug']}/invitations",
        headers=org["admin"],
        json={"email": "x@acme.com", "role": "owner"},
    )
    assert resp.status_code == 403


def test_owner_can_invite_admin(client, org):
    resp = client.post(
        f"/api/orgs/{org['slug']}/invitations",
        headers=org["owner"],
        json={"email": "newadmin@acme.com", "role": "admin"},
    )
    assert resp.status_code == 201


def test_cannot_demote_last_owner(client, org):
    members = client.get(
        f"/api/orgs/{org['slug']}/members", headers=org["owner"]
    ).json()
    owner_membership = next(m for m in members if m["role"] == "owner")
    resp = client.patch(
        f"/api/orgs/{org['slug']}/members/{owner_membership['id']}",
        headers=org["owner"],
        json={"role": "member"},
    )
    assert resp.status_code == 409


def test_admin_cannot_change_owner_role(client, org):
    members = client.get(
        f"/api/orgs/{org['slug']}/members", headers=org["admin"]
    ).json()
    owner_membership = next(m for m in members if m["role"] == "owner")
    resp = client.patch(
        f"/api/orgs/{org['slug']}/members/{owner_membership['id']}",
        headers=org["admin"],
        json={"role": "member"},
    )
    assert resp.status_code == 403


def test_admin_can_promote_member_to_admin(client, org):
    members = client.get(
        f"/api/orgs/{org['slug']}/members", headers=org["admin"]
    ).json()
    member_membership = next(
        m for m in members if m["user"]["email"] == "member@acme.com"
    )
    resp = client.patch(
        f"/api/orgs/{org['slug']}/members/{member_membership['id']}",
        headers=org["admin"],
        json={"role": "admin"},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "admin"
