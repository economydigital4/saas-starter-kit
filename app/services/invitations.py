"""Invitation business logic: create, list, revoke, and accept.

Accepting an invitation is the only path (besides being an organization's
founder) by which a user joins a tenant, which keeps membership creation in a
single, auditable place.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Invitation, Membership, Organization, User
from app.models.enums import InvitationStatus, Role
from app.services.organizations import get_membership
from app.services.util import random_token


class InvitationError(Exception):
    """Raised for invalid invitation operations (mapped to HTTP 4xx)."""


def create_invitation(
    db: Session,
    *,
    organization: Organization,
    email: str,
    role: Role,
    invited_by: User,
) -> Invitation:
    """Create a pending invitation, or re-issue a token for an existing one."""

    email = email.lower()

    existing = db.scalar(
        select(Invitation).where(
            Invitation.organization_id == organization.id,
            Invitation.email == email,
        )
    )
    if existing is not None:
        if existing.status == InvitationStatus.ACCEPTED:
            raise InvitationError("User has already accepted an invitation.")
        # Re-activate a previously revoked/pending invite with a fresh token.
        existing.status = InvitationStatus.PENDING
        existing.role = role
        existing.token = random_token()
        existing.invited_by_id = invited_by.id
        db.flush()
        return existing

    invitation = Invitation(
        organization_id=organization.id,
        email=email,
        role=role,
        status=InvitationStatus.PENDING,
        token=random_token(),
        invited_by_id=invited_by.id,
    )
    db.add(invitation)
    db.flush()
    return invitation


def list_invitations(db: Session, *, organization_id: int) -> list[Invitation]:
    return list(
        db.scalars(
            select(Invitation)
            .where(Invitation.organization_id == organization_id)
            .order_by(Invitation.created_at.desc())
        )
    )


def revoke_invitation(db: Session, *, invitation: Invitation) -> Invitation:
    if invitation.status == InvitationStatus.ACCEPTED:
        raise InvitationError("Cannot revoke an accepted invitation.")
    invitation.status = InvitationStatus.REVOKED
    db.flush()
    return invitation


def accept_invitation(db: Session, *, token: str, user: User) -> Membership:
    """Accept a pending invitation and materialize the membership.

    The accepting user's email must match the invited email, closing off the
    obvious privilege-escalation vector of guessing another tenant's token.
    """

    invitation = db.scalar(select(Invitation).where(Invitation.token == token))
    if invitation is None:
        raise InvitationError("Invitation not found.")
    if invitation.status != InvitationStatus.PENDING:
        raise InvitationError("Invitation is no longer pending.")
    if invitation.email != user.email.lower():
        raise InvitationError("This invitation was issued to a different email.")

    existing = get_membership(
        db, user_id=user.id, organization_id=invitation.organization_id
    )
    if existing is not None:
        invitation.status = InvitationStatus.ACCEPTED
        db.flush()
        return existing

    membership = Membership(
        user_id=user.id,
        organization_id=invitation.organization_id,
        role=invitation.role,
    )
    db.add(membership)
    invitation.status = InvitationStatus.ACCEPTED
    db.flush()
    return membership
