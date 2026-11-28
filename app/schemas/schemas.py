"""Pydantic request/response models (the public API contract).

Keeping these separate from the ORM models means the wire format can evolve
independently of the database schema and never accidentally leaks internal
columns such as password hashes.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import ExportCaseStatus, InvitationStatus, Role

# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    # Optional name for the organization created alongside the first user.
    organization_name: str | None = Field(default=None, max_length=200)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime


# --------------------------------------------------------------------------- #
# Organizations & memberships
# --------------------------------------------------------------------------- #


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    created_at: datetime


class MembershipOut(BaseModel):
    """A membership enriched with the related user for member listings."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Role
    user: UserOut
    created_at: datetime


class OrganizationWithRole(BaseModel):
    """An organization plus the caller's role in it (org-switcher payload)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    role: Role


class MemberRoleUpdate(BaseModel):
    role: Role


# --------------------------------------------------------------------------- #
# Invitations
# --------------------------------------------------------------------------- #


class InvitationCreate(BaseModel):
    email: EmailStr
    role: Role = Role.MEMBER


class InvitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: Role
    status: InvitationStatus
    token: str
    created_at: datetime


class InvitationAccept(BaseModel):
    token: str = Field(min_length=1)


# --------------------------------------------------------------------------- #
# Projects (sample tenant-scoped resource)
# --------------------------------------------------------------------------- #


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    name: str
    description: str
    created_by_id: int | None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------- #
# Misc
# --------------------------------------------------------------------------- #


class Message(BaseModel):
    detail: str


# --------------------------------------------------------------------------- #
# Export cases
# --------------------------------------------------------------------------- #


class ExportCaseCreate(BaseModel):
    proforma_number: str = Field(min_length=1, max_length=100)


class ExportCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    case_number: str
    proforma_number: str
    status: ExportCaseStatus
    created_at: datetime
    updated_at: datetime
