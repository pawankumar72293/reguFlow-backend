
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.policy_mapping import PolicyMapping


class PolicyMappingRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict):

        mapping = PolicyMapping(**data)

        self.db.add(mapping)
        self.db.commit()
        self.db.refresh(mapping)

        return mapping

    def get_by_id(self, mapping_id, organization_id):

        statement = select(PolicyMapping).where(
            PolicyMapping.id == mapping_id,
            PolicyMapping.organization_id == organization_id,
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(PolicyMapping)
            .where(
                PolicyMapping.organization_id == organization_id
            )
            .order_by(PolicyMapping.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, mapping, data):

        for key, value in data.items():
            setattr(mapping, key, value)

        self.db.commit()
        self.db.refresh(mapping)

        return mapping
