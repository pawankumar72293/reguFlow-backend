from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.document_version import DocumentVersion
from app.models.regulatory import RegulatoryUpdate
from app.models.regulatory_change import RegulatoryChange
from app.models.regulatory_document import RegulatoryDocument
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_source_repository import RegulatorySourceRepository
from app.services.regulatory_monitoring_service import RegulatoryMonitoringService

router = APIRouter(
    prefix="/regulatory-sources",
    tags=["Regulatory Monitoring"],
)


class SourceCreate(BaseModel):

    organization_id: int

    name: str = Field(min_length=2, max_length=200)
    authority: str = Field(min_length=2, max_length=100)
    jurisdiction: str = Field(min_length=2, max_length=100)

    source_type: str = "website"
    source_url: HttpUrl
    check_interval_hours: int = Field(default=6, ge=1, le=168)


class SourceUpdate(BaseModel):

    name: str | None = None
    authority: str | None = None
    jurisdiction: str | None = None
    source_type: str | None = None
    source_url: HttpUrl | None = None
    is_active: bool | None = None
    check_interval_hours: int | None = Field(default=None, ge=1, le=168)


def verify_org(db, organization_id, user_id):
    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )
    if not organization:
        raise HTTPException(404, "Organization not found")


@router.get("/presets")
def list_preset_sources(
    current_user: User = Depends(get_current_user),
):
    return {
        "presets": RegulatoryMonitoringService(None).get_presets()  # type: ignore[arg-type]
    }


@router.post("/seed-defaults")
def seed_default_sources(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)
    summary = RegulatoryMonitoringService(db).seed_default_sources(
        organization_id=organization_id,
        user_id=current_user.id,
    )
    return {
        "message": "Default government regulatory sources synchronized",
        **summary,
    }


@router.post("/check-due")
def check_due_sources(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)
    return RegulatoryMonitoringService(db).run_due_checks(
        organization_id=organization_id
    )


@router.post("/")
def create_source(
    data: SourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, data.organization_id, current_user.id)

    repository = RegulatorySourceRepository(db)
    source_url_str = str(data.source_url)
    if repository.get_by_url(source_url_str, data.organization_id):
        raise HTTPException(
            409,
            "A regulatory monitoring source with this URL is already registered.",
        )

    now = datetime.now(timezone.utc)

    source = repository.create(
        {
            **data.model_dump(mode="json"),
            "next_check_at": now,
            "created_by": current_user.id,
        }
    )

    return {
        "message": "Regulatory source created",
        "source_id": source.id,
        "name": source.name,
        "is_active": source.is_active,
        "check_interval_hours": source.check_interval_hours,
    }


@router.get("/")
def list_sources(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    sources = RegulatorySourceRepository(db).get_all(organization_id)

    return {
        "total": len(sources),
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "authority": s.authority,
                "jurisdiction": s.jurisdiction,
                "source_type": s.source_type,
                "source_url": s.source_url,
                "is_active": s.is_active,
                "check_interval_hours": s.check_interval_hours,
                "last_checked_at": s.last_checked_at,
                "next_check_at": s.next_check_at,
            }
            for s in sources
        ],
    }


@router.get("/{source_id}")
def get_source(
    source_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    source = RegulatorySourceRepository(db).get_by_id(source_id, organization_id)
    if not source:
        raise HTTPException(404, "Source not found")

    return {
        "id": source.id,
        "name": source.name,
        "authority": source.authority,
        "jurisdiction": source.jurisdiction,
        "source_type": source.source_type,
        "source_url": source.source_url,
        "is_active": source.is_active,
        "check_interval_hours": source.check_interval_hours,
        "last_checked_at": source.last_checked_at,
        "next_check_at": source.next_check_at,
    }


@router.patch("/{source_id}")
def update_source(
    source_id: int,
    organization_id: int,
    data: SourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    repository = RegulatorySourceRepository(db)
    source = repository.get_by_id(source_id, organization_id)
    if not source:
        raise HTTPException(404, "Source not found")

    updates = data.model_dump(exclude_unset=True, mode="json")
    if "check_interval_hours" in updates and updates["check_interval_hours"] is not None:
        base_time = source.last_checked_at or datetime.now(timezone.utc)
        updates["next_check_at"] = base_time + timedelta(
            hours=int(updates["check_interval_hours"])
        )

    repository.update(source, updates)

    return {
        "message": "Regulatory source updated",
        "source_id": source.id,
        "is_active": source.is_active,
        "check_interval_hours": source.check_interval_hours,
        "next_check_at": source.next_check_at,
    }


@router.post("/{source_id}/check-now")
def check_source_now(
    source_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    source = RegulatorySourceRepository(db).get_by_id(source_id, organization_id)
    if not source:
        raise HTTPException(404, "Source not found")

    return RegulatoryMonitoringService(db).check_source(source)


@router.delete("/{source_id}")
def delete_source(
    source_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    verify_org(db, organization_id, current_user.id)

    repository = RegulatorySourceRepository(db)
    source = repository.get_by_id(source_id, organization_id)
    if not source:
        raise HTTPException(404, "Source not found")

    db.execute(
        update(RegulatoryUpdate)
        .where(RegulatoryUpdate.source_id == source.id)
        .values(source_id=None)
    )

    doc_ids = list(
        db.scalars(
            select(RegulatoryDocument.id).where(
                RegulatoryDocument.source_id == source.id,
                RegulatoryDocument.organization_id == organization_id,
            )
        ).all()
    )

    if doc_ids:
        db.execute(
            delete(RegulatoryChange).where(RegulatoryChange.document_id.in_(doc_ids))
        )
        db.execute(
            delete(DocumentVersion).where(DocumentVersion.document_id.in_(doc_ids))
        )
        db.execute(
            delete(RegulatoryDocument).where(RegulatoryDocument.id.in_(doc_ids))
        )

    db.delete(source)
    db.commit()

    return {
        "message": "Regulatory source deleted",
        "source_id": source_id,
        "deleted_documents": len(doc_ids),
    }
