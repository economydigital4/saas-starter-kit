"""Full CRUD lifecycle for the tenant-scoped Projects resource."""

from __future__ import annotations


def _slug_of(client, headers):
    return client.get("/api/orgs", headers=headers).json()[0]["slug"]


def test_project_crud_lifecycle(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)

    # Create
    created = client.post(
        f"/api/orgs/{slug}/projects",
        headers=owner,
        json={"name": "Launch Plan", "description": "Initial draft"},
    )
    assert created.status_code == 201, created.text
    project = created.json()
    assert project["name"] == "Launch Plan"
    assert project["organization_id"]
    pid = project["id"]

    # Read (single)
    got = client.get(f"/api/orgs/{slug}/projects/{pid}", headers=owner)
    assert got.status_code == 200
    assert got.json()["description"] == "Initial draft"

    # List
    listing = client.get(f"/api/orgs/{slug}/projects", headers=owner)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    # Update (partial)
    updated = client.patch(
        f"/api/orgs/{slug}/projects/{pid}",
        headers=owner,
        json={"description": "Revised and approved"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Launch Plan"  # unchanged
    assert updated.json()["description"] == "Revised and approved"

    # Delete
    deleted = client.delete(f"/api/orgs/{slug}/projects/{pid}", headers=owner)
    assert deleted.status_code == 200

    # Gone
    assert client.get(f"/api/orgs/{slug}/projects/{pid}", headers=owner).status_code == 404
    assert client.get(f"/api/orgs/{slug}/projects", headers=owner).json() == []


def test_create_project_validation(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    resp = client.post(
        f"/api/orgs/{slug}/projects",
        headers=owner,
        json={"name": "", "description": "x"},
    )
    assert resp.status_code == 422


def test_update_missing_project_404(client, register):
    owner = register(client, "owner@acme.com", organization_name="Acme")
    slug = _slug_of(client, owner)
    resp = client.patch(
        f"/api/orgs/{slug}/projects/999",
        headers=owner,
        json={"name": "Ghost"},
    )
    assert resp.status_code == 404
