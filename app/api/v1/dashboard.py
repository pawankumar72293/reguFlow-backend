
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository

from app.models.obligation import Obligation
from app.models.policy import Policy
from app.models.control import Control
from app.models.gap import Gap
from app.models.business_impact import BusinessImpact
from app.models.corrective_action import CorrectiveAction
from app.models.approval import Approval


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)


def count_records(db, model, organization_id):
    return db.scalar(
        select(func.count())
        .select_from(model)
        .where(model.organization_id == organization_id)
    ) or 0


@router.get("/summary")
def dashboard_summary(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    return {
        "success": True,
        "organization_id": organization_id,
        "summary": {
            "total_obligations": count_records(
                db, Obligation, organization_id
            ),
            "total_policies": count_records(
                db, Policy, organization_id
            ),
            "total_controls": count_records(
                db, Control, organization_id
            ),
            "total_gaps": count_records(
                db, Gap, organization_id
            ),
            "total_business_impacts": count_records(
                db, BusinessImpact, organization_id
            ),
            "total_corrective_actions": count_records(
                db, CorrectiveAction, organization_id
            ),
            "total_approvals": count_records(
                db, Approval, organization_id
            )
        }
    }
