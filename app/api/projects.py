"""Project endpoints — the tenant-scoped sample CRUD resource.

Read operations are available to any member; write operations require at least
the ADMIN role. Every handler resolves the project through the tenant-scoped
service, so a project id belonging to another organization is indistinguishable
from one that does not exist.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentMembership, CurrentUser, require_role
from app.core.database import get_db
from app.models.enums import Role
from app.schemas.schemas import (
    Message,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from app.services import projects as project_service

router = APIRouter(prefix="/api/orgs/{org_slug}/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut], summary="List projects in the org")
def list_projects(
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> list[ProjectOut]:
    return project_service.list_projects(
        db, organization_id=membership.organization_id
    )


@router.post(
    "",
    response_model=ProjectOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Create a project (admin or owner)",
)
def create_project(
    payload: ProjectCreate,
    membership: CurrentMembership,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectOut:
    project = project_service.create_project(
        db,
        organization_id=membership.organization_id,
        name=payload.name,
        description=payload.description,
        created_by=current_user,
    )
    db.commit()
    db.refresh(project)
    return project


@router.get(
    "/{project_id}",
    response_model=ProjectOut,
    summary="Fetch a single project",
)
def get_project(
    project_id: int,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectOut:
    project = project_service.get_project(
        db, organization_id=membership.organization_id, project_id=project_id
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


@router.patch(
    "/{project_id}",
    response_model=ProjectOut,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Update a project (admin or owner)",
)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> ProjectOut:
    project = project_service.get_project(
        db, organization_id=membership.organization_id, project_id=project_id
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    project = project_service.update_project(
        db, project=project, name=payload.name, description=payload.description
    )
    db.commit()
    db.refresh(project)
    return project


@router.delete(
    "/{project_id}",
    response_model=Message,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Delete a project (admin or owner)",
)
def delete_project(
    project_id: int,
    membership: CurrentMembership,
    db: Annotated[Session, Depends(get_db)],
) -> Message:
    project = project_service.get_project(
        db, organization_id=membership.organization_id, project_id=project_id
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    project_service.delete_project(db, project=project)
    db.commit()
    return Message(detail="Project deleted.")
