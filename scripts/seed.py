"""Seed the database with a realistic, self-contained demo dataset.

Running this script is idempotent: it is safe to run repeatedly because it
looks up existing users/orgs by their natural keys before creating them. Run
it with::

    python -m scripts.seed

It prints a short summary and the demo credentials you can log in with.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.database import SessionLocal, create_all
from app.models.enums import Role
from app.services import invitations as invite_service
from app.services import organizations as org_service
from app.services import projects as project_service
from app.services import users as user_service

DEMO_PASSWORD = "Password123!"


@dataclass(frozen=True)
class SeedUser:
    email: str
    full_name: str


# A small cast of characters spread across two independent tenants so the
# tenant-isolation story is immediately visible in the UI.
FOUNDER = SeedUser("owner@acme.io", "Ada Owner")
ADMIN = SeedUser("admin@acme.io", "Alan Admin")
MEMBER = SeedUser("member@acme.io", "Mia Member")
RIVAL = SeedUser("owner@globex.io", "Grace Rival")


def _get_or_create_user(db, seed: SeedUser):
    user = user_service.get_by_email(db, seed.email)
    if user is None:
        user = user_service.create_user(
            db,
            email=seed.email,
            full_name=seed.full_name,
            password=DEMO_PASSWORD,
        )
    return user


def _ensure_org(db, *, name: str, slug: str, owner):
    from app.models.entities import Organization

    org = db.query(Organization).filter(Organization.slug == slug).one_or_none()
    if org is None:
        org = org_service.create_organization(db, name=name, owner=owner, slug=slug)
    return org


def _ensure_member(db, *, org, user, role: Role):
    membership = org_service.get_membership(
        db, user_id=user.id, organization_id=org.id
    )
    if membership is None:
        from app.models.entities import Membership

        membership = Membership(user_id=user.id, organization_id=org.id, role=role)
        db.add(membership)
        db.flush()
    return membership


def main() -> None:
    create_all()
    db = SessionLocal()
    try:
        founder = _get_or_create_user(db, FOUNDER)
        admin = _get_or_create_user(db, ADMIN)
        member = _get_or_create_user(db, MEMBER)
        rival = _get_or_create_user(db, RIVAL)

        acme = _ensure_org(db, name="Acme Inc", slug="acme", owner=founder)
        globex = _ensure_org(db, name="Globex Corp", slug="globex", owner=rival)

        _ensure_member(db, org=acme, user=admin, role=Role.ADMIN)
        _ensure_member(db, org=acme, user=member, role=Role.MEMBER)

        # A pending invitation to showcase the member-management UI.
        try:
            invite_service.create_invitation(
                db,
                organization=acme,
                email="pending@acme.io",
                role=Role.MEMBER,
                invited_by=founder,
            )
        except invite_service.InvitationError:
            pass

        # Seed a few tenant-scoped projects per organization.
        _seed_projects(
            db,
            acme,
            founder,
            [
                ("Website Redesign", "Ship the new marketing site and design system."),
                ("Mobile App v2", "Native rewrite with offline-first sync."),
                ("Q3 Analytics", "Self-serve dashboards for the growth team."),
            ],
        )
        _seed_projects(
            db,
            globex,
            rival,
            [
                ("Data Warehouse", "Consolidate reporting into a single lakehouse."),
                ("Billing Migration", "Move invoicing to the new metering service."),
            ],
        )

        db.commit()
        _print_summary(db, acme, globex)
    finally:
        db.close()


def _seed_projects(db, org, creator, items):
    existing = {p.name for p in project_service.list_projects(db, organization_id=org.id)}
    for name, description in items:
        if name in existing:
            continue
        project_service.create_project(
            db,
            organization_id=org.id,
            name=name,
            description=description,
            created_by=creator,
        )


def _print_summary(db, acme, globex) -> None:
    print("Database seeded.\n")
    print("Demo credentials (password for all accounts: %s)" % DEMO_PASSWORD)
    print("  owner@acme.io     -> owner  of 'Acme Inc'")
    print("  admin@acme.io     -> admin  of 'Acme Inc'")
    print("  member@acme.io    -> member of 'Acme Inc'")
    print("  owner@globex.io   -> owner  of 'Globex Corp'")
    print()
    for org in (acme, globex):
        n = len(project_service.list_projects(db, organization_id=org.id))
        print(f"  {org.name!r} (slug={org.slug!r}): {n} projects")


if __name__ == "__main__":
    main()
