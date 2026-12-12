
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.obligation_repository import ObligationRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.policy_mapping_repository import PolicyMappingRepository
from app.services.gemini_service import GeminiRateLimitError, GeminiService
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
                "suggested_amendment": item.suggested_amendment,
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

    AuditLogRepository(db).record(
        organization_id=organization_id,
        user_id=current_user.id,
        actor_name=current_user.full_name or current_user.email,
        actor_role="Compliance Reviewer",
        action=f"Policy Mapping {data.review_status.title()}",
        resource_type="PolicyMapping",
        resource_id=mapping.id,
        resource_name=f"Mapping #{mapping.id} (Obligation #{mapping.obligation_id})",
        details=f"Mapping review status updated to {mapping.review_status}.",
    )

    return {
        "message": "Mapping review updated",
        "mapping_id": mapping.id,
        "review_status": mapping.review_status,
    }


@router.post("/{mapping_id}/suggest-amendment")
def suggest_policy_amendment(
    mapping_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    repository = PolicyMappingRepository(db)
    mapping = repository.get_by_id(mapping_id, organization_id)
    if not mapping:
        raise HTTPException(404, "Mapping not found")

    obligation = ObligationRepository(db).get_by_id(
        mapping.obligation_id, organization_id
    )
    policy = PolicyRepository(db).get_by_id(mapping.policy_id, organization_id)
    if not obligation or not policy:
        raise HTTPException(404, "Linked obligation or policy not found")

    prompt = f"""You are a senior regulatory compliance legal policy writer.

A compliance obligation is currently mapped with status "{mapping.mapping_status}" against an internal company policy.
Draft a clear, enforceable policy clause amendment (redline text) that closes any coverage gap without inventing external laws.

OBLIGATION TITLE: {obligation.title}
OBLIGATION REQUIREMENT: {obligation.description}
STATUTORY QUOTE: {obligation.exact_source_text}

INTERNAL POLICY ({policy.name}, v{policy.version}):
{policy.content or policy.description or "No body text provided."}

GAP / RATIONALE:
{mapping.rationale or "None specified."}

Return plain professional text containing:
1. Summary of Policy Gap
2. Recommended Clause Addition / Replacement Text (ready to paste into the policy)
"""

    try:
        draft = GeminiService().generate_raw(prompt, json_mode=False)
    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)
    except ValueError as error:
        raise HTTPException(400, str(error))

    mapping = repository.update(mapping, {"suggested_amendment": draft})

    AuditLogRepository(db).record(
        organization_id=organization_id,
        user_id=current_user.id,
        actor_name=current_user.full_name or current_user.email,
        actor_role="AI Policy Drafting",
        action="Policy Amendment Drafted",
        resource_type="Policy",
        resource_id=policy.id,
        resource_name=policy.name,
        details=f"Drafted AI policy redline for Obligation #{obligation.id}.",
    )

    return {
        "mapping_id": mapping.id,
        "policy_id": policy.id,
        "obligation_id": obligation.id,
        "suggested_amendment": mapping.suggested_amendment,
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

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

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

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

    except ValueError as error:
        raise HTTPException(400, str(error))
