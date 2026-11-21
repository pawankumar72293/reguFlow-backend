
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.corrective_action_repository import CorrectiveActionRepository
from app.repositories.approval_repository import ApprovalRepository


router = APIRouter(
    prefix="/approvals",
    tags=["Approval Workflow"]
)


class ApprovalCreate(BaseModel):

    organization_id: int
    corrective_action_id: int
    reviewer_id: int


class ApprovalDecision(BaseModel):

    status: str
    review_comment: str = Field(min_length=3)


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


def verify_member(db, organization_id, user_id):

    membership = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not membership:
        raise HTTPException(
            400,
            "Reviewer is not a member of this organization"
        )


@router.post("/")
def create_approval(
    data: ApprovalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    action = CorrectiveActionRepository(db).get_by_id(
        data.corrective_action_id,
        data.organization_id
    )

    if not action:
        raise HTTPException(404, "Corrective action not found")

    if action.status == "cancelled":
        raise HTTPException(
            400,
            "Cancelled action cannot be submitted for approval"
        )

    if data.reviewer_id == current_user.id:
        raise HTTPException(
            400,
            "You cannot review your own submission"
        )

    verify_member(
        db, data.organization_id, data.reviewer_id
    )

    repository = ApprovalRepository(db)

    existing = repository.get_all(data.organization_id)

    for item in existing:
        if (
            item.corrective_action_id == data.corrective_action_id
            and item.status == "pending"
        ):
            raise HTTPException(
                409,
                "An approval is already pending for this action"
            )

    approval = repository.create({
        "organization_id": data.organization_id,
        "corrective_action_id": data.corrective_action_id,
        "requested_by": current_user.id,
        "reviewer_id": data.reviewer_id,
        "status": "pending"
    })

    return {
        "message": "Approval request created",
        "approval_id": approval.id,
        "status": approval.status
    }


@router.get("/")
def list_approvals(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    records = ApprovalRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(records),
        "approvals": [
            {
                "id": item.id,
                "corrective_action_id": item.corrective_action_id,
                "requested_by": item.requested_by,
                "reviewer_id": item.reviewer_id,
                "status": item.status,
                "created_at": item.created_at,
                "reviewed_at": item.reviewed_at
            }
            for item in records
        ]
    }


@router.get("/{approval_id}")
def get_approval(
    approval_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    approval = ApprovalRepository(db).get_by_id(
        approval_id, organization_id
    )

    if not approval:
        raise HTTPException(404, "Approval not found")

    return {
        "id": approval.id,
        "corrective_action_id": approval.corrective_action_id,
        "requested_by": approval.requested_by,
        "reviewer_id": approval.reviewer_id,
        "status": approval.status,
        "review_comment": approval.review_comment,
        "created_at": approval.created_at,
        "reviewed_at": approval.reviewed_at
    }


@router.patch("/{approval_id}/decision")
def make_decision(
    approval_id: int,
    organization_id: int,
    data: ApprovalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    if data.status not in ("approved", "rejected"):
        raise HTTPException(
            400,
            "Decision must be approved or rejected"
        )

    repository = ApprovalRepository(db)

    approval = repository.get_by_id(
        approval_id, organization_id
    )

    if not approval:
        raise HTTPException(404, "Approval not found")

    if approval.reviewer_id != current_user.id:
        raise HTTPException(
            403,
            "Only the assigned reviewer can make this decision"
        )

    if approval.status != "pending":
        raise HTTPException(
            400,
            "This approval has already been reviewed"
        )

    updated = repository.update(
        approval,
        {
            "status": data.status,
            "review_comment": data.review_comment,
            "reviewed_at": datetime.now(timezone.utc)
        }
    )

    return {
        "message": "Approval decision recorded",
        "approval_id": updated.id,
        "status": updated.status,
        "reviewed_at": updated.reviewed_at
    }
