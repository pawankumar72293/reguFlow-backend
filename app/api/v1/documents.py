
from fastapi import (
    APIRouter, Depends, HTTPException,
    UploadFile, File, Query, status
)
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.api.dependencies import get_current_user

from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.document_repository import DocumentRepository
from app.services.document_service import DocumentService

from app.schemas.document import (
    DocumentResponse,
    DocumentStatusResponse,
    DocumentVersionResponse,
)

router = APIRouter(
    prefix="/documents",
    tags=["Document Management"],
)


def verify_organization(db, organization_id, user_id):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id,
    )

    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found",
        )


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    organization_id: int = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    filename = (file.filename or "document.pdf").strip()
    content_type = (file.content_type or "").lower()
    allowed_types = {"application/pdf", "application/x-pdf"}

    if content_type not in allowed_types and not (
        content_type == "application/octet-stream" and filename.lower().endswith(".pdf")
    ):
        raise HTTPException(400, "Only PDF files are allowed")

    max_size = settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024
    file_bytes = await file.read(max_size + 1)

    try:
        return DocumentService(db).upload(
            file_bytes=file_bytes,
            filename=file.filename or "document.pdf",
            organization_id=organization_id,
            user_id=current_user.id,
        )
    except ValueError as error:
        raise HTTPException(400, str(error))


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    return DocumentRepository(db).list(organization_id)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    document = DocumentRepository(db).get(
        document_id,
        organization_id,
    )

    if not document:
        raise HTTPException(404, "Document not found")

    return document


@router.post(
    "/{document_id}/extract",
    response_model=DocumentResponse,
)
def extract_document(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    repository = DocumentRepository(db)
    document = repository.get(document_id, organization_id)

    if not document:
        raise HTTPException(404, "Document not found")

    try:
        return DocumentService(db).extract_text(document)
    except ValueError as error:
        raise HTTPException(422, str(error))


@router.get(
    "/{document_id}/status",
    response_model=DocumentStatusResponse,
)
def document_status(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    document = DocumentRepository(db).get(
        document_id,
        organization_id,
    )

    if not document:
        raise HTTPException(404, "Document not found")

    return {
        "document_id": document.id,
        "status": document.status,
    }


@router.get(
    "/{document_id}/versions",
    response_model=list[DocumentVersionResponse],
)
def document_versions(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    repository = DocumentRepository(db)
    document = repository.get(document_id, organization_id)

    if not document:
        raise HTTPException(404, "Document not found")

    return repository.get_versions(document_id)


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_organization(db, organization_id, current_user.id)

    document = DocumentRepository(db).get(
        document_id,
        organization_id,
    )

    if not document:
        raise HTTPException(404, "Document not found")

    DocumentService(db).delete_document(document)

    return {
        "message": "Document deleted successfully",
        "document_id": document_id,
    }
