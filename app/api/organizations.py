"""Organization, membership, and invitation endpoints.

Route naming embeds the tenant slug (``/api/orgs/{org_slug}/...``) so tenant
scope is explicit in every URL and enforced by the ``get_current_membership``
dependency for the whole sub-router.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import (
    CurrentMembership,
    CurrentUser,
    get_current_membership,
    require_role,
)
from app.core.database import get_db
from app.models.enums import Role
from app.schemas.schemas import (
    InvitationAccept,
    InvitationCreate,
    InvitationOut,
    MemberRoleUpdate,
    MembershipOut,
    Message,
    OrganizationCreate,
    OrganizationOut,
    OrganizationWithRole,
)
from app.services import invitations as invite_service
from app.services import organizations as org_service
from app.services.invitations import InvitationError

router = APIRouter(prefix="/api", tags=["organizations"])


# --------------------------------------------------------------------------- #
# Organization collection (not tenant-scoped — keyed by the current user)
# --------------------------------------------------------------------------- #


@router.get(
    "/orgs",
    response_model=list[OrganizationWithRole],
    summary="List organizations the current user belongs to",
)
def list_my_orgs(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[OrganizationWithRole]:
    pairs = org_service.list_user_organizations(db, user_id=current_user.id)
    return [
        OrganizationWithRole(id=org.id, name=org.name, slug=org.slug, role=role)
        for org, role in pairs
    ]


@router.post(
    "/orgs",
    response_model=OrganizationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new organization (caller becomes its owner)",
)
def create_org(
    payload: OrganizationCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationOut:
    org = org_service.create_organization(
        db, name=payload.name, owner=current_user, slug=payload.slug
    )
    db.commit()
    db.refresh(org)
    return org


# --------------------------------------------------------------------------- #
# Single organization (tenant-scoped)
# --------------------------------------------------------------------------- #


@router.get(
    "/orgs/{org_slug}",
    response_model=OrganizationOut,
    summary="Fetch a single organization the caller is a member of",
)
def get_org(membership: CurrentMembership) -> OrganizationOut:
    return membership.organization


@router.get(
    "/orgs/{org_slug}/members",
    response_model=list[MembershipOut],
    summary="List members of an organization",
)
def list_members(
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> list[MembershipOut]:
    return org_service.list_members(
        db, organization_id=membership.organization_id
    )


@router.patch(
    "/orgs/{org_slug}/members/{member_id}",
    response_model=MembershipOut,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Change a member's role (admin or owner only)",
)
def update_member_role(
    member_id: int,
    payload: MemberRoleUpdate,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> MembershipOut:
    target = _get_org_member(db, membership.organization_id, member_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Member not found.")

    # Only an owner may grant or revoke the owner role.
    if (
        payload.role == Role.OWNER or target.role == Role.OWNER
    ) and membership.role != Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner can manage the owner role.",
        )

    # Never allow demoting the final owner — it would orphan the tenant.
    if (
        target.role == Role.OWNER
        and payload.role != Role.OWNER
        and org_service.count_owners(db, organization_id=membership.organization_id)
        <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An organization must always have at least one owner.",
        )

    target.role = payload.role
    db.commit()
    db.refresh(target)
    return target


@router.delete(
    "/orgs/{org_slug}/members/{member_id}",
    response_model=Message,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Remove a member from an organization",
)
def remove_member(
    member_id: int,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> Message:
    target = _get_org_member(db, membership.organization_id, member_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Member not found.")

    if target.role == Role.OWNER and membership.role != Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner can remove another owner.",
        )
    if (
        target.role == Role.OWNER
        and org_service.count_owners(db, organization_id=membership.organization_id)
        <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove the last owner of an organization.",
        )

    db.delete(target)
    db.commit()
    return Message(detail="Member removed.")


# --------------------------------------------------------------------------- #
# Invitations (tenant-scoped, admin+)
# --------------------------------------------------------------------------- #


@router.get(
    "/orgs/{org_slug}/invitations",
    response_model=list[InvitationOut],
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="List invitations for an organization",
)
def list_invitations(
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> list[InvitationOut]:
    return invite_service.list_invitations(
        db, organization_id=membership.organization_id
    )


@router.post(
    "/orgs/{org_slug}/invitations",
    response_model=InvitationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Invite a user to the organization by email",
)
def create_invitation(
    payload: InvitationCreate,
    membership: CurrentMembership,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> InvitationOut:
    # An admin may not mint an owner invitation; only owners can.
    if payload.role == Role.OWNER and membership.role != Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner can invite another owner.",
        )
    try:
        invitation = invite_service.create_invitation(
            db,
            organization=membership.organization,
            email=payload.email,
            role=payload.role,
            invited_by=current_user,
        )
    except InvitationError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    db.commit()
    db.refresh(invitation)
    return invitation


@router.delete(
    "/orgs/{org_slug}/invitations/{invitation_id}",
    response_model=Message,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Revoke a pending invitation",
)
def revoke_invitation(
    invitation_id: int,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> Message:
    invitations = invite_service.list_invitations(
        db, organization_id=membership.organization_id
    )
    invitation = next((i for i in invitations if i.id == invitation_id), None)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    try:
        invite_service.revoke_invitation(db, invitation=invitation)
    except InvitationError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    db.commit()
    return Message(detail="Invitation revoked.")


@router.post(
    "/invitations/accept",
    response_model=OrganizationWithRole,
    summary="Accept an invitation using its token",
)
def accept_invitation(
    payload: InvitationAccept,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationWithRole:
    try:
        membership = invite_service.accept_invitation(
            db, token=payload.token, user=current_user
        )
    except InvitationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    db.commit()
    db.refresh(membership)
    org = membership.organization
    return OrganizationWithRole(
        id=org.id, name=org.name, slug=org.slug, role=membership.role
    )


# --------------------------------------------------------------------------- #
# Internal helpers
# --------------------------------------------------------------------------- #


def _get_org_member(db: Session, organization_id: int, member_id: int):
    from app.models.entities import Membership

    return (
        db.query(Membership)
        .filter(
            Membership.id == member_id,
            Membership.organization_id == organization_id,
        )
        .one_or_none()
    )
