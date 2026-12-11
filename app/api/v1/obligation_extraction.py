
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_document_repository import (
    RegulatoryDocumentRepository
)
from app.repositories.audit_log_repository import AuditLogRepository
from app.services.gemini_service import GeminiRateLimitError
from app.services.obligation_extraction_service import (
    ObligationExtractionService
)

from app.repositories.obligation_repository import (
    ObligationRepository
)

router = APIRouter(
    prefix="/obligation-extraction",
    tags=["Obligation Extraction"]
)


class ObligationExtractionRequest(BaseModel):
    organization_id: int
    document_id: int = Field(gt=0)


@router.post("/extract")
def extract_obligations(
    data: ObligationExtractionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    organization = OrganizationRepository(db).get_for_user(
        data.organization_id,
        current_user.id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    document = RegulatoryDocumentRepository(db).get_by_id(
        data.document_id,
        data.organization_id
    )

    if not document:
        raise HTTPException(404, "Document not found")

    if not document.content:
        raise HTTPException(400, "Document content is empty")

    try:
        service = ObligationExtractionService(db)

        result = service.extract_from_regulatory_document(
            data.document_id,
            data.organization_id,
        )

        AuditLogRepository(db).record(
            organization_id=data.organization_id,
            user_id=current_user.id,
            actor_name=current_user.full_name or current_user.email,
            actor_role="Compliance Analyst",
            action="Obligations Extracted (Gov Feed)",
            resource_type="RegulatoryDocument",
            resource_id=document.id,
            resource_name=document.title,
            details=f"Extracted {result.get('total_obligations', 0)} obligation(s).",
        )

        return {
            "success": True,
            "document_id": data.document_id,
            "result": result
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

@router.get("/list")
def list_obligations(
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

    repository = ObligationRepository(db)

    obligations = repository.get_by_organization(
        organization_id
    )

    return {
        "success": True,
        "total": len(obligations),
        "obligations": [
            {
                "id": item.id,
                "title": item.title,
                "description": item.description,
                "status": item.status,
                "created_at": item.created_at
            }
            for item in obligations
        ]
    }
