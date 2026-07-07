"""Tenant isolation — the core multi-tenancy guarantee.

These tests assert that a user in one organization can neither read nor mutate
another organization's data, and that a non-member cannot even confirm the
existence of a tenant.
"""

from __future__ import annotations


def _create_project(client, headers, slug, name="Secret Project"):
    resp = client.post(
        f"/api/orgs/{slug}/projects",
        headers=headers,
        json={"name": name, "description": "confidential"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _slug_of(client, headers):
    return client.get("/api/orgs", headers=headers).json()[0]["slug"]


def test_user_cannot_list_another_orgs_projects(client, register):
    acme = register(client, "a@acme.com", organization_name="Acme")
    globex = register(client, "b@globex.com", organization_name="Globex")

    acme_slug = _slug_of(client, acme)
    _create_project(client, acme, acme_slug, "Acme Roadmap")

    # Globex user tries to read Acme's project collection.
    resp = client.get(f"/api/orgs/{acme_slug}/projects", headers=globex)
    assert resp.status_code == 404  # existence not disclosed


def test_user_cannot_fetch_another_orgs_project_by_id(client, register):
    acme = register(client, "a@acme.com", organization_name="Acme")
    globex = register(client, "b@globex.com", organization_name="Globex")

    acme_slug = _slug_of(client, acme)
    globex_slug = _slug_of(client, globex)
    project = _create_project(client, acme, acme_slug)

    # Using Globex's own (accessible) slug but Acme's project id must 404.
    resp = client.get(
        f"/api/orgs/{globex_slug}/projects/{project['id']}", headers=globex
    )
    assert resp.status_code == 404


def test_user_cannot_delete_another_orgs_project(client, register):
    acme = register(client, "a@acme.com", organization_name="Acme")
    globex = register(client, "b@globex.com", organization_name="Globex")

    acme_slug = _slug_of(client, acme)
    globex_slug = _slug_of(client, globex)
    project = _create_project(client, acme, acme_slug)

    resp = client.delete(
        f"/api/orgs/{globex_slug}/projects/{project['id']}", headers=globex
    )
    assert resp.status_code == 404

    # And the project is still there for its rightful owner.
    still = client.get(f"/api/orgs/{acme_slug}/projects/{project['id']}", headers=acme)
    assert still.status_code == 200


def test_org_listing_is_scoped_to_the_user(client, register):
    acme = register(client, "a@acme.com", organization_name="Acme")
    register(client, "b@globex.com", organization_name="Globex")

    orgs = client.get("/api/orgs", headers=acme).json()
    names = {o["name"] for o in orgs}
    assert names == {"Acme"}  # never sees Globex


def test_non_member_cannot_read_members_list(client, register):
    acme = register(client, "a@acme.com", organization_name="Acme")
    outsider = register(client, "b@globex.com", organization_name="Globex")
    acme_slug = _slug_of(client, acme)

    resp = client.get(f"/api/orgs/{acme_slug}/members", headers=outsider)
    assert resp.status_code == 404
