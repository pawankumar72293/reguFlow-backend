
from sqlalchemy import select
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
            RegulatorySource.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(RegulatorySource)
            .where(
                RegulatorySource.organization_id == organization_id
            )
            .order_by(RegulatorySource.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, source, data):

        for key, value in data.items():
            setattr(source, key, value)

        self.db.commit()
        self.db.refresh(source)

        return source
