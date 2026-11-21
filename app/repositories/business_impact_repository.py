
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business_impact import BusinessImpact


class BusinessImpactRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):

        assessment = BusinessImpact(**data)

        self.db.add(assessment)
        self.db.commit()
        self.db.refresh(assessment)

        return assessment

    def get_by_id(self, assessment_id, organization_id):

        statement = select(BusinessImpact).where(
            BusinessImpact.id == assessment_id,
            BusinessImpact.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(BusinessImpact)
            .where(
                BusinessImpact.organization_id == organization_id
            )
            .order_by(BusinessImpact.created_at.desc())
        )

        return list(self.db.scalars(statement).all())
