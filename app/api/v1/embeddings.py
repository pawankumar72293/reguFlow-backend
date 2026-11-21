
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.services.document_embedding_service import DocumentEmbeddingService


router = APIRouter(
    prefix="/documents",
    tags=["AI Embeddings"],
)


@router.post("/{document_id}/embeddings")
def generate_document_embeddings(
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

    try:
        return DocumentEmbeddingService(db).process_document(
            document_id,
            organization_id,
        )

    except ValueError as error:
        raise HTTPException(400, str(error))
