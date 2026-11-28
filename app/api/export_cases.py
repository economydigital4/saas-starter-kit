"""Export case endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentMembership, CurrentUser, require_role
from app.core.database import get_db
from app.models.enums import Role
from app.schemas.schemas import ExportCaseCreate, ExportCaseOut
from app.services import export_cases as export_case_service

router = APIRouter(
    prefix="/api/orgs/{org_slug}/export-cases",
    tags=["export cases"],
)


@router.post(
    "",
    response_model=ExportCaseOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ADMIN))],
    summary="Create an export case",
)
def create_export_case(
    payload: ExportCaseCreate,
    membership: CurrentMembership,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ExportCaseOut:
    case = export_case_service.create_export_case(
        db,
        organization_id=membership.organization_id,
        proforma_number=payload.proforma_number,
        created_by=current_user,
    )
    db.commit()
    db.refresh(case)
    return case
