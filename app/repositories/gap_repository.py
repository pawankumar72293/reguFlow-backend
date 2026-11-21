
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gap import Gap


class GapRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict):

        gap = Gap(**data)

        self.db.add(gap)
        self.db.commit()
        self.db.refresh(gap)

        return gap

    def get_by_id(self, gap_id, organization_id):

        statement = select(Gap).where(
            Gap.id == gap_id,
            Gap.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(Gap)
            .where(Gap.organization_id == organization_id)
            .order_by(Gap.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, gap, data):

        for key, value in data.items():
            setattr(gap, key, value)

        self.db.commit()
        self.db.refresh(gap)

        return gap
