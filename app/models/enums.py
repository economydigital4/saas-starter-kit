"""Enumerations shared across ORM models and API schemas."""

from __future__ import annotations

import enum


class Role(str, enum.Enum):
    """A member's role within a single organization.

    Roles are ordered by privilege. ``OWNER`` > ``ADMIN`` > ``MEMBER``. The
    :meth:`rank` helper is used by the RBAC dependencies to express minimum
    privilege requirements without hard-coding comparisons everywhere.
    """

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"

    @property
    def rank(self) -> int:
        return _ROLE_RANK[self]

    def satisfies(self, required: "Role") -> bool:
        """Return ``True`` if this role meets or exceeds ``required``."""

        return self.rank >= required.rank


_ROLE_RANK: dict[Role, int] = {
    Role.OWNER: 3,
    Role.ADMIN: 2,
    Role.MEMBER: 1,
}


class InvitationStatus(str, enum.Enum):
    """Lifecycle of an organization invitation."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
