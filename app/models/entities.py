"""SQLAlchemy ORM models for the multi-tenant domain.

Tenancy model
-------------
* A :class:`User` is a global identity (one login, many organizations).
* An :class:`Organization` is a tenant. All tenant-scoped data hangs off it.
* A :class:`Membership` is the many-to-many link between users and
  organizations and carries the user's :class:`Role` in that tenant.
* :class:`Invitation` records pending onboarding by email.
* :class:`Project` is the sample tenant-scoped resource; every project is
  owned by exactly one organization and is invisible to every other tenant.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base
from app.models.enums import ExportCaseStatus, InvitationStatus, PartnerType, Role, TaskStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Adds server-managed ``created_at`` / ``updated_at`` columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(default=True)

    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    # A URL-friendly, globally unique handle for the tenant.
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)

    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    projects: Mapped[list["Project"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
    invitations: Mapped[list["Invitation"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class Membership(TimestampMixin, Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "organization_id", name="uq_user_org"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[Role] = mapped_column(
        Enum(Role, values_callable=lambda e: [m.value for m in e]),
        default=Role.MEMBER,
    )

    user: Mapped["User"] = relationship(back_populates="memberships")
    organization: Mapped["Organization"] = relationship(back_populates="memberships")


class Invitation(TimestampMixin, Base):
    __tablename__ = "invitations"
    __table_args__ = (
        UniqueConstraint("organization_id", "email", name="uq_org_invite_email"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320), index=True)
    role: Mapped[Role] = mapped_column(
        Enum(Role, values_callable=lambda e: [m.value for m in e]),
        default=Role.MEMBER,
    )
    status: Mapped[InvitationStatus] = mapped_column(
        Enum(
            InvitationStatus,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=InvitationStatus.PENDING,
        index=True,
    )
    # Opaque token the invitee presents to accept the invitation.
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invited_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    organization: Mapped["Organization"] = relationship(back_populates="invitations")


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    organization: Mapped["Organization"] = relationship(back_populates="projects")


class ExportCase(TimestampMixin, Base):
    """Central export case owned by an exporting organization."""

    __tablename__ = "export_cases"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "case_number",
            name="uq_export_case_org_number",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
    )
    case_number: Mapped[str] = mapped_column(String(50), index=True)
    proforma_number: Mapped[str] = mapped_column(String(100))
    status: Mapped[ExportCaseStatus] = mapped_column(
        Enum(
            ExportCaseStatus,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=ExportCaseStatus.OPEN,
        index=True,
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class ExportCasePartner(Base):
    """Grants a partner organization access to an assigned export case."""

    __tablename__ = "export_case_partners"
    __table_args__ = (
        UniqueConstraint(
            "export_case_id",
            "partner_type",
            name="uq_case_partner_type",
        ),
        UniqueConstraint(
            "export_case_id",
            "partner_organization_id",
            name="uq_case_partner_org",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    export_case_id: Mapped[int] = mapped_column(
        ForeignKey("export_cases.id", ondelete="CASCADE"),
        index=True,
    )
    partner_organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
    )
    partner_type: Mapped[PartnerType] = mapped_column(
        Enum(
            PartnerType,
            values_callable=lambda e: [m.value for m in e],
        ),
    )


class Task(TimestampMixin, Base):
    """An operational task assigned through a valid case-partner allocation."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    export_case_partner_id: Mapped[int] = mapped_column(
        ForeignKey("export_case_partners.id", ondelete="CASCADE"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[TaskStatus] = mapped_column(
        Enum(
            TaskStatus,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=TaskStatus.PENDING,
        index=True,
    )
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class Activity(Base):
    """Append-only audit event associated with an export case."""

    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    export_case_id: Mapped[int] = mapped_column(
        ForeignKey("export_cases.id", ondelete="CASCADE"),
        index=True,
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(100))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        index=True,
    )


class Document(TimestampMixin, Base):
    """A file record attached to an export case or partner workflow."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    export_case_id: Mapped[int] = mapped_column(
        ForeignKey("export_cases.id", ondelete="CASCADE"),
        index=True,
    )
    export_case_partner_id: Mapped[int | None] = mapped_column(
        ForeignKey("export_case_partners.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    document_type: Mapped[str] = mapped_column(String(80))
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
    )
    mime_type: Mapped[str] = mapped_column(String(150))
    size_bytes: Mapped[int]
    checksum_sha256: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="")
