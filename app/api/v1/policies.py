
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.policy_repository import PolicyRepository


router = APIRouter(
    prefix="/policies",
    tags=["Policy Management"],
)


class PolicyCreate(BaseModel):
    organization_id: int
    name: str = Field(min_length=2, max_length=255)
    description: str | None = None
    policy_type: str = Field(min_length=2, max_length=100)
    content: str = Field(min_length=10)
    version: str = "1.0"


class PolicyUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    content: str | None = None
    version: str | None = None
    status: str | None = None


def verify_organization(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_policy(
    data: PolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(
        db,
        data.organization_id,
        current_user.id,
    )

    repository = PolicyRepository(db)

    policy = repository.create({
        **data.model_dump(),
        "created_by": current_user.id,
        "status": "draft",
    })

    return {
        "message": "Policy created successfully",
        "policy_id": policy.id,
        "name": policy.name,
        "status": policy.status,
    }


@router.get("/")
def list_policies(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    policies = PolicyRepository(db).get_all(organization_id)

    return {
        "total": len(policies),
        "policies": [
            {
                "id": p.id,
                "name": p.name,
                "policy_type": p.policy_type,
                "version": p.version,
                "status": p.status,
            }
            for p in policies
        ],
    }


@router.get("/{policy_id}")
def get_policy(
    policy_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    policy = PolicyRepository(db).get_by_id(
        policy_id,
        organization_id,
    )

    if not policy:
        raise HTTPException(404, "Policy not found")

    return {
        "id": policy.id,
        "name": policy.name,
        "description": policy.description,
        "policy_type": policy.policy_type,
        "content": policy.content,
        "version": policy.version,
        "status": policy.status,
    }


@router.patch("/{policy_id}")
def update_policy(
    policy_id: int,
    organization_id: int,
    data: PolicyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    repository = PolicyRepository(db)

    policy = repository.get_by_id(policy_id, organization_id)

    if not policy:
        raise HTTPException(404, "Policy not found")

    updates = data.model_dump(exclude_unset=True)

    if "status" in updates and updates["status"] not in (
        "draft", "active", "archived"
    ):
        raise HTTPException(400, "Invalid policy status")

    updated = repository.update(policy, updates)

    return {
        "message": "Policy updated",
        "policy_id": updated.id,
        "status": updated.status,
    }


@router.delete("/{policy_id}")
def delete_policy(
    policy_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    repository = PolicyRepository(db)

    policy = repository.get_by_id(policy_id, organization_id)

    if not policy:
        raise HTTPException(404, "Policy not found")

    repository.delete(policy)

    return {"message": "Policy deleted successfully"}
