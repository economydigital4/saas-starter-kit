"""Enumerations shared across ORM models and API schemas."""

from __future__ import annotations

import enum


class Role(str, enum.Enum):
    """A member's role within a single organization."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"

    @property
    def rank(self) -> int:
        return _ROLE_RANK[self]

    def satisfies(self, required: "Role") -> bool:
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


class PartnerType(str, enum.Enum):
    """Operational partner categories in export coordination."""

    LOGISTICS = "logistics"
    CUSTOMS = "customs"
    FINANCE = "finance"


class ExportCaseStatus(str, enum.Enum):
    """Overall lifecycle of an export case."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskStatus(str, enum.Enum):
    """Lifecycle of an operational task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
