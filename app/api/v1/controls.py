
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.control_repository import ControlRepository


router = APIRouter(
    prefix="/controls",
    tags=["Control Management"]
)


class ControlCreate(BaseModel):

    organization_id: int
    policy_id: int
    name: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)
    control_type: str
    owner_department: str | None = None
    testing_frequency: str = "quarterly"


class ControlUpdate(BaseModel):

    name: str | None = None
    description: str | None = None
    owner_department: str | None = None
    testing_frequency: str | None = None
    effectiveness: str | None = None
    status: str | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_control(
    data: ControlCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    policy = PolicyRepository(db).get_by_id(
        data.policy_id, data.organization_id
    )

    if not policy:
        raise HTTPException(404, "Policy not found")

    if policy.status != "active":
        raise HTTPException(400, "Only active policies can have controls")

    if data.control_type not in ("preventive", "detective", "corrective"):
        raise HTTPException(400, "Invalid control type")

    if data.testing_frequency not in (
        "monthly", "quarterly", "annually", "continuous"
    ):
        raise HTTPException(400, "Invalid testing frequency")

    control = ControlRepository(db).create({
        **data.model_dump(),
        "effectiveness": "not_tested",
        "status": "active"
    })

    return {
        "message": "Control created successfully",
        "control_id": control.id,
        "name": control.name
    }


@router.get("/")
def list_controls(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    controls = ControlRepository(db).get_all(organization_id)

    return {
        "total": len(controls),
        "controls": [
            {
                "id": c.id,
                "policy_id": c.policy_id,
                "name": c.name,
                "control_type": c.control_type,
                "owner_department": c.owner_department,
                "testing_frequency": c.testing_frequency,
                "effectiveness": c.effectiveness,
                "status": c.status
            }
            for c in controls
        ]
    }


@router.patch("/{control_id}")
def update_control(
    control_id: int,
    organization_id: int,
    data: ControlUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    repository = ControlRepository(db)

    control = repository.get_by_id(control_id, organization_id)

    if not control:
        raise HTTPException(404, "Control not found")

    updates = data.model_dump(exclude_unset=True)

    if "effectiveness" in updates and updates["effectiveness"] not in (
        "effective", "partially_effective",
        "ineffective", "not_tested"
    ):
        raise HTTPException(400, "Invalid effectiveness")

    if "status" in updates and updates["status"] not in (
        "active", "inactive"
    ):
        raise HTTPException(400, "Invalid status")

    if "testing_frequency" in updates and updates["testing_frequency"] not in (
        "monthly", "quarterly", "annually", "continuous"
    ):
        raise HTTPException(400, "Invalid testing frequency")

    updated = repository.update(control, updates)

    return {
        "message": "Control updated",
        "control_id": updated.id,
        "effectiveness": updated.effectiveness
    }


@router.delete("/{control_id}")
def delete_control(
    control_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    repository = ControlRepository(db)

    control = repository.get_by_id(control_id, organization_id)

    if not control:
        raise HTTPException(404, "Control not found")

    repository.delete(control)

    return {"message": "Control deleted successfully"}
