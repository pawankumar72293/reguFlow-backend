
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.obligation_repository import ObligationRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.policy_mapping_repository import PolicyMappingRepository
from app.services.policy_mapping_ai_service import (
    PolicyMappingAIService
)

router = APIRouter(
    prefix="/policy-mappings",
    tags=["Policy Mapping"],
)


class MappingCreate(BaseModel):

    organization_id: int
    obligation_id: int
    policy_id: int

    mapping_status: str

    rationale: str = Field(min_length=3)
    supporting_policy_text: str | None = None


class MappingReview(BaseModel):

    review_status: str


def verify_organization(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_mapping(
    data: MappingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(
        db,
        data.organization_id,
        current_user.id,
    )

    obligation = ObligationRepository(db).get_by_id(
        data.obligation_id,
        data.organization_id,
    )

    if not obligation:
        raise HTTPException(404, "Obligation not found")

    policy = PolicyRepository(db).get_by_id(
        data.policy_id,
        data.organization_id,
    )

    if not policy:
        raise HTTPException(404, "Policy not found")

    if data.mapping_status not in (
        "covered",
        "partially_covered",
        "not_covered",
    ):
        raise HTTPException(400, "Invalid mapping status")

    repository = PolicyMappingRepository(db)

    existing = repository.get_all(data.organization_id)

    if any(
        item.obligation_id == data.obligation_id
        and item.policy_id == data.policy_id
        for item in existing
    ):
        raise HTTPException(409, "Mapping already exists")

    mapping = repository.create({
        **data.model_dump(),
        "review_status": "pending",
    })

    return {
        "message": "Policy mapping created",
        "mapping_id": mapping.id,
        "mapping_status": mapping.mapping_status,
        "review_status": mapping.review_status,
    }


@router.get("/")
def list_mappings(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    mappings = PolicyMappingRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(mappings),
        "mappings": [
            {
                "id": item.id,
                "obligation_id": item.obligation_id,
                "policy_id": item.policy_id,
                "mapping_status": item.mapping_status,
                "rationale": item.rationale,
                "review_status": item.review_status,
            }
            for item in mappings
        ],
    }


@router.patch("/{mapping_id}/review")
def review_mapping(
    mapping_id: int,
    organization_id: int,
    data: MappingReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    verify_organization(db, organization_id, current_user.id)

    if data.review_status not in ("approved", "rejected"):
        raise HTTPException(400, "Invalid review status")

    repository = PolicyMappingRepository(db)

    mapping = repository.get_by_id(
        mapping_id,
        organization_id,
    )

    if not mapping:
        raise HTTPException(404, "Mapping not found")

    mapping = repository.update(
        mapping,
        {
            "review_status": data.review_status,
            "reviewed_by": current_user.id,
            "reviewed_at": datetime.now(timezone.utc),
        },
    )

    return {
        "message": "Mapping review updated",
        "mapping_id": mapping.id,
        "review_status": mapping.review_status,
    }

@router.post("/ai-suggest")
def ai_suggest_mapping(
    data: MappingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(
        db,
        data.organization_id,
        current_user.id,
    )

    try:
        service = PolicyMappingAIService(db)

        result = service.suggest_mapping(
            data.organization_id,
            data.obligation_id,
            data.policy_id,
        )

        return {
            "success": True,
            "message": "AI mapping suggestion generated",
            "suggestion": result,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))

@router.post("/ai-suggest/save")
def save_ai_mapping_suggestion(
    data: MappingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(
        db,
        data.organization_id,
        current_user.id,
    )

    try:
        service = PolicyMappingAIService(db)

        suggestion = service.suggest_mapping(
            data.organization_id,
            data.obligation_id,
            data.policy_id,
        )

        repository = PolicyMappingRepository(db)

        existing = repository.get_all(data.organization_id)

        if any(
            item.obligation_id == data.obligation_id
            and item.policy_id == data.policy_id
            for item in existing
        ):
            raise HTTPException(409, "Mapping already exists")

        mapping = repository.create(suggestion)

        return {
            "success": True,
            "message": "AI mapping saved for human review",
            "mapping_id": mapping.id,
            "mapping_status": mapping.mapping_status,
            "review_status": mapping.review_status,
            "confidence_score": mapping.confidence_score,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))
