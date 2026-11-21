
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.obligation import Obligation


class ObligationRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_many(self, obligations: list[dict]):

        records = [
            Obligation(**item)
            for item in obligations
        ]

        self.db.add_all(records)
        self.db.commit()

        for record in records:
            self.db.refresh(record)

        return records

    def get_by_organization(
        self,
        organization_id: int,
    ):

        statement = (
            select(Obligation)
            .where(
                Obligation.organization_id == organization_id
            )
            .order_by(Obligation.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_by_id(
        self,
        obligation_id: int,
        organization_id: int,
    ):

        statement = select(Obligation).where(
            Obligation.id == obligation_id,
            Obligation.organization_id == organization_id,
        )

        return self.db.scalar(statement)
