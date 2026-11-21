
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.services.document_chunk_service import DocumentChunkService


router = APIRouter(
    prefix="/documents",
    tags=["AI Document Processing"],
)


@router.post("/{document_id}/chunks")
def process_document_chunks(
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
        return DocumentChunkService(db).process_document(
            document_id,
            organization_id,
        )

    except ValueError as error:
        raise HTTPException(400, str(error))


@router.get("/{document_id}/chunks")
def get_document_chunks(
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
        chunks = DocumentChunkService(db).get_document_chunks(
            document_id,
            organization_id,
        )

        return {
            "document_id": document_id,
            "total_chunks": len(chunks),
            "chunks": [
                {
                    "id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "character_count": chunk.character_count,
                }
                for chunk in chunks
            ],
        }

    except ValueError as error:
        raise HTTPException(404, str(error))
