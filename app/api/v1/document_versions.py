
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_document_repository import RegulatoryDocumentRepository
from app.repositories.document_version_repository import DocumentVersionRepository
from app.services.document_version_service import DocumentVersionService


router = APIRouter(
    prefix="/document-versions",
    tags=["Document Version Management"]
)


class VersionCreate(BaseModel):
    organization_id: int
    document_id: int
    content: str = Field(min_length=1)


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_version(
    data: VersionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    document = RegulatoryDocumentRepository(db).get_by_id(
        data.document_id,
        data.organization_id
    )

    if not document:
        raise HTTPException(404, "Document not found")

    try:
        result = DocumentVersionService(db).save_version(
            data.document_id,
            data.content
        )

        return result

    except ValueError as error:
        raise HTTPException(404, str(error))


@router.get("/{document_id}")
def get_version_history(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    document = RegulatoryDocumentRepository(db).get_by_id(
        document_id, organization_id
    )

    if not document:
        raise HTTPException(404, "Document not found")

    versions = DocumentVersionRepository(db).get_history(
        document_id
    )

    return {
        "document_id": document_id,
        "total_versions": len(versions),
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "change_type": v.change_type,
                "content_hash": v.content_hash,
                "created_at": v.created_at
            }
            for v in versions
        ]
    }
