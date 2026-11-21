
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_source_repository import RegulatorySourceRepository
from app.repositories.regulatory_document_repository import RegulatoryDocumentRepository

from app.services.regulatory_fetcher import RegulatoryFetcher


router = APIRouter(
    prefix="/regulatory-documents",
    tags=["Regulatory Documents"]
)


class DocumentFetchRequest(BaseModel):

    organization_id: int
    source_id: int
    document_url: HttpUrl
    title: str = Field(min_length=3, max_length=500)


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/fetch")
def fetch_document(
    data: DocumentFetchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    source = RegulatorySourceRepository(db).get_by_id(
        data.source_id,
        data.organization_id
    )

    if not source or not source.is_active:
        raise HTTPException(404, "Active regulatory source not found")

    # Only fetch documents belonging to the registered source domain.
    from urllib.parse import urlparse

    source_host = urlparse(source.source_url).hostname
    document_host = urlparse(str(data.document_url)).hostname

    if not source_host or source_host != document_host:
        raise HTTPException(
            400,
            "Document URL must belong to the registered source domain"
        )

    try:
        result = RegulatoryFetcher().fetch_url(
            str(data.document_url)
        )
    except Exception:
        raise HTTPException(
            502,
            "Unable to fetch regulatory document"
        )

    repository = RegulatoryDocumentRepository(db)

    existing = repository.find_by_hash(
        result["content_hash"],
        data.organization_id
    )

    if existing:
        return {
            "message": "Document already exists",
            "document_id": existing.id,
            "duplicate": True
        }

    document = repository.create({
        "organization_id": data.organization_id,
        "source_id": data.source_id,
        "title": data.title,
        "document_url": result["url"],
        "document_type": result["document_type"],
        "content": result["content"],
        "content_hash": result["content_hash"]
    })

    return {
        "message": "Document fetched and saved",
        "document_id": document.id,
        "document_type": document.document_type,
        "duplicate": False
    }


@router.get("/")
def list_documents(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    documents = RegulatoryDocumentRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(documents),
        "documents": [
            {
                "id": d.id,
                "source_id": d.source_id,
                "title": d.title,
                "document_url": d.document_url,
                "document_type": d.document_type,
                "fetched_at": d.fetched_at
            }
            for d in documents
        ]
    }


@router.get("/{document_id}")
def get_document(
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

    return {
        "id": document.id,
        "source_id": document.source_id,
        "title": document.title,
        "document_url": document.document_url,
        "document_type": document.document_type,
        "content": document.content,
        "content_hash": document.content_hash,
        "fetched_at": document.fetched_at
    }
