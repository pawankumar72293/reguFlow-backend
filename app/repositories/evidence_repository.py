
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.evidence import Evidence


class EvidenceRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict):

        evidence = Evidence(**data)

        self.db.add(evidence)
        self.db.commit()
        self.db.refresh(evidence)

        return evidence

    def get_by_id(self, evidence_id, organization_id):

        statement = select(Evidence).where(
            Evidence.id == evidence_id,
            Evidence.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_by_test(self, test_id, organization_id):

        statement = (
            select(Evidence)
            .where(
                Evidence.control_test_id == test_id,
                Evidence.organization_id == organization_id
            )
            .order_by(Evidence.created_at.desc())
        )

        return list(self.db.scalars(statement).all())
