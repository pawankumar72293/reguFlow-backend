import json
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_document_repository import RegulatoryDocumentRepository
from app.repositories.regulatory_source_repository import RegulatorySourceRepository
from app.services.regulatory_monitoring_service import RegulatoryMonitoringService

router = APIRouter(
    prefix="/regulatory-documents",
    tags=["Regulatory Documents"],
)


class DocumentFetchRequest(BaseModel):

    organization_id: int
    source_id: int
    document_url: HttpUrl
    title: str = Field(min_length=3, max_length=500)
    external_doc_id: str | None = Field(default=None, max_length=255)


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
    current_user: User = Depends(get_current_user),
):
    verify_org(db, data.organization_id, current_user.id)

    source = RegulatorySourceRepository(db).get_by_id(
        data.source_id,
        data.organization_id,
    )

    if not source or not source.is_active:
        raise HTTPException(404, "Active regulatory source not found")

    source_host = urlparse(source.source_url).hostname
    document_host = urlparse(str(data.document_url)).hostname

    if not source_host or source_host != document_host:
        raise HTTPException(
            400,
            "Document URL must belong to the registered source domain",
        )

    try:
        outcome = RegulatoryMonitoringService(db).ingest_or_update_document(
            organization_id=data.organization_id,
            source_id=data.source_id,
            user_id=current_user.id,
            title=data.title,
            document_url=str(data.document_url),
            external_doc_id=data.external_doc_id,
        )
    except Exception:
        raise HTTPException(502, "Unable to fetch regulatory document")

    if outcome["status"] == "unchanged":
        return {
            "message": "Document already exists (content unchanged)",
            **outcome,
        }

    if outcome["status"] == "updated":
        return {
            "message": "Document update detected and new version saved",
            **outcome,
        }

    return {
        "message": "Document fetched and saved",
        **outcome,
    }


@router.get("/")
def list_documents(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    documents = RegulatoryDocumentRepository(db).get_all(organization_id)

    return {
        "total": len(documents),
        "documents": [
            {
                "id": d.id,
                "source_id": d.source_id,
                "external_doc_id": d.external_doc_id,
                "title": d.title,
                "document_url": d.document_url,
                "document_type": d.document_type,
                "content_hash": d.content_hash,
                "version_number": d.version_number,
                "manual_review_required": d.manual_review_required,
                "review_reason": d.review_reason,
                "summary": " ".join((d.content or "").split())[:260],
                "fetched_at": d.fetched_at,
            }
            for d in documents
        ],
    }


@router.get("/{document_id}")
def get_document(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    document = RegulatoryDocumentRepository(db).get_by_id(
        document_id, organization_id
    )
    if not document:
        raise HTTPException(404, "Document not found")

    parsed_assets = None
    if document.extracted_assets:
        try:
            parsed_assets = json.loads(document.extracted_assets)
        except Exception:
            parsed_assets = None

    return {
        "id": document.id,
        "source_id": document.source_id,
        "external_doc_id": document.external_doc_id,
        "title": document.title,
        "document_url": document.document_url,
        "document_type": document.document_type,
        "storage_key": document.storage_key,
        "content": document.content,
        "content_hash": document.content_hash,
        "version_number": document.version_number,
        "manual_review_required": document.manual_review_required,
        "review_reason": document.review_reason,
        "extracted_assets": parsed_assets,
        "fetched_at": document.fetched_at,
    }
