
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.regulatory_source_repository import RegulatorySourceRepository


router = APIRouter(
    prefix="/regulatory-sources",
    tags=["Regulatory Monitoring"]
)


class SourceCreate(BaseModel):

    organization_id: int

    name: str = Field(min_length=2, max_length=200)
    authority: str = Field(min_length=2, max_length=100)
    jurisdiction: str = Field(min_length=2, max_length=100)

    source_type: str = "website"
    source_url: HttpUrl


class SourceUpdate(BaseModel):

    name: str | None = None
    authority: str | None = None
    jurisdiction: str | None = None
    source_type: str | None = None
    source_url: HttpUrl | None = None
    is_active: bool | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_source(
    data: SourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    repository = RegulatorySourceRepository(db)

    source = repository.create({
        **data.model_dump(mode="json"),
        "created_by": current_user.id
    })

    return {
        "message": "Regulatory source created",
        "source_id": source.id,
        "name": source.name,
        "is_active": source.is_active
    }


@router.get("/")
def list_sources(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    sources = RegulatorySourceRepository(db).get_all(
        organization_id
    )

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
                "last_checked_at": s.last_checked_at
            }
            for s in sources
        ]
    }


@router.get("/{source_id}")
def get_source(
    source_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    source = RegulatorySourceRepository(db).get_by_id(
        source_id, organization_id
    )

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
        "last_checked_at": source.last_checked_at
    }


@router.patch("/{source_id}")
def update_source(
    source_id: int,
    organization_id: int,
    data: SourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    repository = RegulatorySourceRepository(db)

    source = repository.get_by_id(
        source_id, organization_id
    )

    if not source:
        raise HTTPException(404, "Source not found")

    updates = data.model_dump(
        exclude_unset=True,
        mode="json"
    )

    repository.update(source, updates)

    return {
        "message": "Regulatory source updated",
        "source_id": source.id,
        "is_active": source.is_active
    }
