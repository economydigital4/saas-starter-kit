"""Export case operations."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.entities import ExportCase, User


def create_export_case(
    db: Session,
    *,
    organization_id: int,
    proforma_number: str,
    created_by: User,
) -> ExportCase:
    case = ExportCase(
        organization_id=organization_id,
        case_number=f"EXP-{uuid4().hex[:12].upper()}",
        proforma_number=proforma_number,
        created_by_id=created_by.id,
    )
    db.add(case)
    db.flush()
    return case
