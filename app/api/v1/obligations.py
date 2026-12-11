
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.obligation_repository import ObligationRepository

from app.services.gemini_service import GeminiRateLimitError
from app.services.obligation_extraction_service import (
    ObligationExtractionService,
)


router = APIRouter(
    prefix="/obligations",
    tags=["AI Obligation Management"],
)


@router.post("/extract/{document_id}")
def extract_obligations(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    document = DocumentRepository(db).get(
        document_id,
        organization_id,
    )

    if not document:
        raise HTTPException(404, "Document not found")

    try:
        return ObligationExtractionService(db).extract(
            document_id,
            organization_id,
        )

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

    except ValueError as error:
        raise HTTPException(400, str(error))


@router.get("/")
def get_obligations(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    records = ObligationRepository(db).get_by_organization(
        organization_id
    )

    return {
        "total": len(records),
        "obligations": [
            {
                "id": item.id,
                "document_id": item.document_id,
                "source_chunk_id": item.source_chunk_id,
                "title": item.title,
                "description": item.description,
                "regulatory_reference": item.regulatory_reference,
                "responsible_department": item.responsible_department,
                "deadline_text": item.deadline_text,
                "priority": item.priority,
                "status": item.status,
                "review_status": item.review_status,
            }
            for item in records
        ],
    }
