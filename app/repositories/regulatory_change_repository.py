
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.regulatory_change import RegulatoryChange


class RegulatoryChangeRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_many(self, changes: list[dict]):

        if not changes:
            return []

        records = [
            RegulatoryChange(**change)
            for change in changes
        ]

        self.db.add_all(records)
        self.db.flush()

        return records

    def get_by_versions(
        self,
        old_version_id: int,
        new_version_id: int
    ):

        statement = (
            select(RegulatoryChange)
            .where(
                RegulatoryChange.old_version_id == old_version_id,
                RegulatoryChange.new_version_id == new_version_id
            )
            .order_by(RegulatoryChange.change_index)
        )

        return list(self.db.scalars(statement).all())

    def get_by_organization(
        self,
        organization_id: int,
        limit: int = 100
    ):

        statement = (
            select(RegulatoryChange)
            .where(
                RegulatoryChange.organization_id == organization_id
            )
            .order_by(RegulatoryChange.created_at.desc())
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())
