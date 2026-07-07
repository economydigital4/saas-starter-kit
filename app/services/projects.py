"""Project CRUD — the sample tenant-scoped resource.

Every query is filtered by ``organization_id``. This is the single most
important invariant in a multi-tenant system: a lookup by primary key alone is
never trusted, because a valid id from *another* tenant must still resolve to
"not found" for the current caller.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Project, User


def list_projects(db: Session, *, organization_id: int) -> list[Project]:
    return list(
        db.scalars(
            select(Project)
            .where(Project.organization_id == organization_id)
            .order_by(Project.created_at.desc())
        )
    )


def get_project(
    db: Session, *, organization_id: int, project_id: int
) -> Project | None:
    """Fetch a project scoped to a tenant. Returns ``None`` if the project does
    not exist *or* belongs to a different organization."""

    return db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.organization_id == organization_id,
        )
    )


def create_project(
    db: Session,
    *,
    organization_id: int,
    name: str,
    description: str,
    created_by: User,
) -> Project:
    project = Project(
        organization_id=organization_id,
        name=name,
        description=description,
        created_by_id=created_by.id,
    )
    db.add(project)
    db.flush()
    return project


def update_project(
    db: Session,
    *,
    project: Project,
    name: str | None,
    description: str | None,
) -> Project:
    if name is not None:
        project.name = name
    if description is not None:
        project.description = description
    db.flush()
    return project


def delete_project(db: Session, *, project: Project) -> None:
    db.delete(project)
    db.flush()
