
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.gap_repository import GapRepository
from app.repositories.corrective_action_repository import CorrectiveActionRepository


router = APIRouter(
    prefix="/corrective-actions",
    tags=["Corrective Action Management"]
)


class ActionCreate(BaseModel):

    organization_id: int
    gap_id: int
    assigned_to: int | None = None

    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)

    priority: str = "medium"
    due_date: date


class ActionUpdate(BaseModel):

    assigned_to: int | None = None
    priority: str | None = None
    status: str | None = None
    due_date: date | None = None
    completion_notes: str | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


def verify_assignee(db, assigned_to, organization_id):

    if assigned_to is None:
        return

    from app.models.user import User
    from app.models.organization import Organization

    membership = db.query(Organization).filter(
        Organization.id == organization_id
    ).first()

    if not membership:
        raise HTTPException(404, "Organization not found")

    # Replace this check with your organization-membership
    # repository if your project uses a separate membership model.
    from app.repositories.organization_repository import OrganizationRepository

    repository = OrganizationRepository(db)

    if not repository.get_for_user(organization_id, assigned_to):
        raise HTTPException(
            400,
            "Assigned user is not a member of this organization"
        )


@router.post("/")
def create_action(
    data: ActionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    gap = GapRepository(db).get_by_id(
        data.gap_id,
        data.organization_id
    )

    if not gap:
        raise HTTPException(404, "Gap not found")

    if gap.status in ("resolved", "accepted"):
        raise HTTPException(400, "Cannot create action for closed gap")

    if data.due_date < date.today():
        raise HTTPException(400, "Due date cannot be in the past")

    if data.priority not in ("low", "medium", "high", "critical"):
        raise HTTPException(400, "Invalid priority")

    verify_assignee(
        db, data.assigned_to, data.organization_id
    )

    action = CorrectiveActionRepository(db).create({
        **data.model_dump(),
        "created_by": current_user.id,
        "status": "pending"
    })

    return {
        "message": "Corrective action created",
        "action_id": action.id,
        "status": action.status
    }


@router.get("/")
def list_actions(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    actions = CorrectiveActionRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(actions),
        "actions": [
            {
                "id": a.id,
                "gap_id": a.gap_id,
                "title": a.title,
                "assigned_to": a.assigned_to,
                "priority": a.priority,
                "status": a.status,
                "due_date": a.due_date
            }
            for a in actions
        ]
    }


@router.patch("/{action_id}")
def update_action(
    action_id: int,
    organization_id: int,
    data: ActionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    repository = CorrectiveActionRepository(db)

    action = repository.get_by_id(
        action_id, organization_id
    )

    if not action:
        raise HTTPException(404, "Action not found")

    updates = data.model_dump(exclude_unset=True)

    if "priority" in updates and updates["priority"] not in (
        "low", "medium", "high", "critical"
    ):
        raise HTTPException(400, "Invalid priority")

    if "status" in updates and updates["status"] not in (
        "pending", "in_progress", "completed", "cancelled"
    ):
        raise HTTPException(400, "Invalid status")

    if "due_date" in updates and updates["due_date"] is not None:
        if updates["due_date"] < date.today():
            raise HTTPException(400, "Due date cannot be in the past")

    if "assigned_to" in updates:
        verify_assignee(
            db, updates["assigned_to"], organization_id
        )

    if updates.get("status") == "completed":

        if not updates.get("completion_notes", action.completion_notes):
            raise HTTPException(
                400,
                "Completion notes are required"
            )

        action.completed_at = datetime.now(timezone.utc)

    elif updates.get("status") in ("pending", "in_progress"):
        action.completed_at = None

    updated = repository.update(action, updates)

    return {
        "message": "Corrective action updated",
        "action_id": updated.id,
        "status": updated.status
    }


@router.get("/{action_id}")
def get_action(
    action_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    action = CorrectiveActionRepository(db).get_by_id(
        action_id, organization_id
    )

    if not action:
        raise HTTPException(404, "Action not found")

    return {
        "id": action.id,
        "gap_id": action.gap_id,
        "title": action.title,
        "description": action.description,
        "assigned_to": action.assigned_to,
        "priority": action.priority,
        "status": action.status,
        "due_date": action.due_date,
        "completion_notes": action.completion_notes,
        "completed_at": action.completed_at
    }
