
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.obligation_repository import ObligationRepository
from app.repositories.control_repository import ControlRepository
from app.repositories.gap_repository import GapRepository
from app.services.gemini_service import GeminiRateLimitError
from app.services.gap_detection_service import GapDetectionService

router = APIRouter(
    prefix="/gaps",
    tags=["Gap Management"]
)


class GapCreate(BaseModel):

    organization_id: int
    obligation_id: int
    control_id: int | None = None

    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)

    severity: str = "medium"
    assigned_department: str | None = None
    due_date: date | None = None


class GapUpdate(BaseModel):

    severity: str | None = None
    status: str | None = None
    assigned_department: str | None = None
    due_date: date | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_gap(
    data: GapCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    obligation = ObligationRepository(db).get_by_id(
        data.obligation_id,
        data.organization_id
    )

    if not obligation:
        raise HTTPException(404, "Obligation not found")

    if data.control_id is not None:

        control = ControlRepository(db).get_by_id(
            data.control_id,
            data.organization_id
        )

        if not control:
            raise HTTPException(404, "Control not found")

    if data.severity not in ("low", "medium", "high", "critical"):
        raise HTTPException(400, "Invalid severity")

    if data.due_date and data.due_date < date.today():
        raise HTTPException(400, "Due date cannot be in the past")

    gap = GapRepository(db).create({
        **data.model_dump(),
        "identified_by": current_user.id,
        "status": "open"
    })

    return {
        "message": "Compliance gap created",
        "gap_id": gap.id,
        "severity": gap.severity,
        "status": gap.status
    }


@router.get("/")
def list_gaps(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    gaps = GapRepository(db).get_all(organization_id)

    return {
        "total": len(gaps),
        "gaps": [
            {
                "id": g.id,
                "obligation_id": g.obligation_id,
                "control_id": g.control_id,
                "title": g.title,
                "severity": g.severity,
                "status": g.status,
                "assigned_department": g.assigned_department,
                "due_date": g.due_date
            }
            for g in gaps
        ]
    }


@router.get("/{gap_id}")
def get_gap(
    gap_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    gap = GapRepository(db).get_by_id(
        gap_id, organization_id
    )

    if not gap:
        raise HTTPException(404, "Gap not found")

    return {
        "id": gap.id,
        "title": gap.title,
        "description": gap.description,
        "obligation_id": gap.obligation_id,
        "control_id": gap.control_id,
        "severity": gap.severity,
        "status": gap.status,
        "assigned_department": gap.assigned_department,
        "due_date": gap.due_date,
        "created_at": gap.created_at
    }


@router.patch("/{gap_id}")
def update_gap(
    gap_id: int,
    organization_id: int,
    data: GapUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    repository = GapRepository(db)

    gap = repository.get_by_id(gap_id, organization_id)

    if not gap:
        raise HTTPException(404, "Gap not found")

    updates = data.model_dump(exclude_unset=True)

    if "severity" in updates and updates["severity"] not in (
        "low", "medium", "high", "critical"
    ):
        raise HTTPException(400, "Invalid severity")

    if "status" in updates and updates["status"] not in (
        "open", "in_progress", "resolved", "accepted"
    ):
        raise HTTPException(400, "Invalid status")

    if "due_date" in updates and updates["due_date"] is not None:
        if updates["due_date"] < date.today():
            raise HTTPException(400, "Due date cannot be in the past")

    if updates.get("status") == "resolved":
        gap.resolved_at = datetime.now(timezone.utc)

    elif updates.get("status") in ("open", "in_progress"):
        gap.resolved_at = None

    updated = repository.update(gap, updates)

    return {
        "message": "Gap updated successfully",
        "gap_id": updated.id,
        "status": updated.status
    }
class GapDetectionRequest(BaseModel):
    organization_id: int
    obligation_id: int


@router.post("/detect")
def detect_gaps(
    data: GapDetectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = OrganizationRepository(db).get_for_user(
        data.organization_id,
        current_user.id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    obligation = ObligationRepository(db).get_by_id(
        data.obligation_id,
        data.organization_id,
    )

    if not obligation:
        raise HTTPException(404, "Obligation not found")

    try:
        result = GapDetectionService(db).detect(
            organization_id=data.organization_id,
            obligation_id=data.obligation_id,
            user_id=current_user.id,
        )

        return result

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

    except ValueError as error:
        raise HTTPException(400, str(error))
