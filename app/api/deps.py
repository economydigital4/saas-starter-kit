"""Reusable FastAPI dependencies: authentication, tenant resolution, RBAC.

The dependency chain is deliberately layered so each router can request
exactly the guarantees it needs:

    get_current_user          -> a valid, active user (from the JWT)
        └─ get_current_membership  -> that user's membership in the org named
                                       by the ``X-Org-Slug`` header / path
             └─ require_role(...)   -> membership meeting a minimum role

Because ``get_current_membership`` only ever returns a membership the caller
actually holds, tenant isolation is enforced structurally: there is no code
path that hands a router a tenant the user is not a member of.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.entities import Membership, Organization, User
from app.models.enums import Role
from app.services import organizations as org_service
from app.services import users as user_service

# ``auto_error=False`` lets us return a consistent 401 payload instead of the
# default terse "Not authenticated" string.
_bearer = HTTPBearer(auto_error=False)

_CREDENTIALS_EXC = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Resolve the bearer token to an active :class:`User`."""

    if credentials is None or not credentials.credentials:
        raise _CREDENTIALS_EXC

    claims = decode_access_token(credentials.credentials)
    if claims is None:
        raise _CREDENTIALS_EXC

    subject = claims.get("sub")
    if subject is None:
        raise _CREDENTIALS_EXC

    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise _CREDENTIALS_EXC

    user = user_service.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _CREDENTIALS_EXC
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def _resolve_org(db: Session, slug: str) -> Organization:
    org = (
        db.query(Organization).filter(Organization.slug == slug).one_or_none()
    )
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )
    return org


def get_current_membership(
    org_slug: Annotated[str, Path(alias="org_slug")],
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Membership:
    """Return the caller's membership in the path-scoped organization.

    A non-member receives ``404`` (not ``403``) so that the very existence of
    another tenant's organization is not disclosed to outsiders.
    """

    org = _resolve_org(db, org_slug)
    membership = org_service.get_membership(
        db, user_id=user.id, organization_id=org.id
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )
    return membership


CurrentMembership = Annotated[Membership, Depends(get_current_membership)]


def require_role(minimum: Role):
    """Dependency factory enforcing a minimum role in the current org.

    Usage::

        @router.post(..., dependencies=[Depends(require_role(Role.ADMIN))])
    """

    def _dependency(membership: CurrentMembership) -> Membership:
        if not membership.role.satisfies(minimum):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Requires '{minimum.value}' role or higher; "
                    f"you are '{membership.role.value}'."
                ),
            )
        return membership

    return _dependency
