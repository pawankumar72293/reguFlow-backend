
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.document_version_repository import DocumentVersionRepository
from app.services.document_version_service import DocumentVersionService
from app.repositories.regulatory_change_repository import (
    RegulatoryChangeRepository
)

router = APIRouter(
    prefix="/change-detection",
    tags=["AI Regulatory Change Detection"]
)


class ChangeDetectionRequest(BaseModel):
    organization_id: int
    old_version_id: int = Field(gt=0)
    new_version_id: int = Field(gt=0)


@router.post("/analyze")
def analyze_changes(
    data: ChangeDetectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    organization = OrganizationRepository(db).get_for_user(
        data.organization_id,
        current_user.id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    version_repo = DocumentVersionRepository(db)

    old_version = db.get(
        __import__(
            "app.models.document_version",
            fromlist=["DocumentVersion"]
        ).DocumentVersion,
        data.old_version_id
    )

    new_version = db.get(
        __import__(
            "app.models.document_version",
            fromlist=["DocumentVersion"]
        ).DocumentVersion,
        data.new_version_id
    )

    if not old_version or not new_version:
        raise HTTPException(404, "Document version not found")

    if old_version.document_id != new_version.document_id:
        raise HTTPException(
            400,
            "Versions must belong to the same document"
        )

    from app.models.regulatory_document import RegulatoryDocument

    document = db.get(
        RegulatoryDocument,
        old_version.document_id
    )

    if not document or document.organization_id != data.organization_id:
        raise HTTPException(404, "Document not found")

    try:
        result = DocumentVersionService(db).analyze_version_changes(
            data.old_version_id,
            data.new_version_id,
            data.organization_id
        )

        return {
            "success": True,
            "message": "Regulatory changes analyzed",
            "result": result
        }

    except ValueError as error:
        raise HTTPException(400, str(error))

    except Exception:
        raise HTTPException(
            500,
            "Change detection failed"
        )

@router.get("/history")
def get_change_history(
    organization_id: int,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if limit < 1 or limit > 500:
        raise HTTPException(
            400,
            "Limit must be between 1 and 500"
        )

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    changes = RegulatoryChangeRepository(
        db
    ).get_by_organization(organization_id, limit)

    return {
        "success": True,
        "total": len(changes),
        "changes": [
            {
                "id": item.id,
                "document_id": item.document_id,
                "old_version_id": item.old_version_id,
                "new_version_id": item.new_version_id,
                "change_type": item.change_type,
                "classification": item.classification,
                "summary": item.summary,
                "compliance_impact": item.compliance_impact,
                "reason": item.reason,
                "recommended_action": item.recommended_action,
                "created_at": item.created_at
            }
            for item in changes
        ]
    }

@router.get("/document/{document_id}")
def get_document_changes(
    document_id: int,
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

    from app.repositories.regulatory_document_repository import (
        RegulatoryDocumentRepository
    )

    document = RegulatoryDocumentRepository(db).get_by_id(
        document_id,
        organization_id
    )

    if not document:
        raise HTTPException(404, "Document not found")

    changes = RegulatoryChangeRepository(
        db
    ).get_by_organization(organization_id, 500)

    document_changes = [
        item for item in changes
        if item.document_id == document_id
    ]

    return {
        "success": True,
        "document_id": document_id,
        "total_changes": len(document_changes),
        "changes": [
            {
                "id": item.id,
                "old_version_id": item.old_version_id,
                "new_version_id": item.new_version_id,
                "change_type": item.change_type,
                "classification": item.classification,
                "summary": item.summary,
                "compliance_impact": item.compliance_impact,
                "recommended_action": item.recommended_action,
                "created_at": item.created_at
            }
            for item in document_changes
        ]
    }
