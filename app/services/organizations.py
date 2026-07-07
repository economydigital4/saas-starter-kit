"""Organization and membership business logic.

Every function here takes an explicit :class:`Session` and returns ORM
instances. HTTP concerns (status codes, auth) live in the API layer; this
module is the reusable, testable core of the tenancy model.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import Membership, Organization, User
from app.models.enums import Role
from app.services.util import slugify


def _unique_slug(db: Session, base: str) -> str:
    """Return ``base`` or ``base-2``, ``base-3`` … until it is unused."""

    slug = base
    suffix = 2
    while db.scalar(select(Organization).where(Organization.slug == slug)) is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def create_organization(
    db: Session,
    *,
    name: str,
    owner: User,
    slug: str | None = None,
) -> Organization:
    """Create an organization and make ``owner`` its first OWNER member."""

    base_slug = slugify(slug or name)
    org = Organization(name=name, slug=_unique_slug(db, base_slug))
    db.add(org)
    db.flush()  # assign org.id before creating the membership

    membership = Membership(user=owner, organization=org, role=Role.OWNER)
    db.add(membership)
    db.flush()
    return org


def get_membership(
    db: Session, *, user_id: int, organization_id: int
) -> Membership | None:
    """Return the caller's membership in an organization, or ``None``."""

    return db.scalar(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.organization_id == organization_id,
        )
    )


def list_user_organizations(db: Session, *, user_id: int) -> list[tuple[Organization, Role]]:
    """Return every organization the user belongs to, with their role."""

    rows = db.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user_id)
        .order_by(Organization.name)
    ).all()
    return [(org, role) for org, role in rows]


def list_members(db: Session, *, organization_id: int) -> list[Membership]:
    """Return all memberships of an organization, owners first."""

    return list(
        db.scalars(
            select(Membership)
            .where(Membership.organization_id == organization_id)
            .order_by(Membership.role, Membership.created_at)
        )
    )


def count_owners(db: Session, *, organization_id: int) -> int:
    """Number of OWNER members — used to prevent removing the last owner."""

    return (
        db.scalar(
            select(func.count(Membership.id)).where(
                Membership.organization_id == organization_id,
                Membership.role == Role.OWNER,
            )
        )
        or 0
    )
