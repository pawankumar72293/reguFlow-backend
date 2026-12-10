from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.regulatory_source import RegulatorySource


class RegulatorySourceRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):
        source = RegulatorySource(**data)
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

    def get_by_id(self, source_id, organization_id):
        statement = select(RegulatorySource).where(
            RegulatorySource.id == source_id,
            RegulatorySource.organization_id == organization_id,
        )
        return self.db.scalar(statement)

    def get_by_url(self, source_url: str, organization_id: int):
        statement = select(RegulatorySource).where(
            RegulatorySource.source_url == source_url,
            RegulatorySource.organization_id == organization_id,
        )
        return self.db.scalar(statement)

    def get_all(self, organization_id):
        statement = (
            select(RegulatorySource)
            .where(RegulatorySource.organization_id == organization_id)
            .order_by(RegulatorySource.created_at.desc())
        )
        return list(self.db.scalars(statement).all())

    def get_due_sources(self, organization_id: int | None = None):
        now = datetime.now(timezone.utc)
        statement = select(RegulatorySource).where(
            RegulatorySource.is_active.is_(True),
            or_(
                RegulatorySource.next_check_at.is_(None),
                RegulatorySource.next_check_at <= now,
            ),
        )
        if organization_id is not None:
            statement = statement.where(
                RegulatorySource.organization_id == organization_id
            )
        return list(self.db.scalars(statement).all())

    def update(self, source, data):
        for key, value in data.items():
            setattr(source, key, value)
        self.db.commit()
        self.db.refresh(source)
        return source
