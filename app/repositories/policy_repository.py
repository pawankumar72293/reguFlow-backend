
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.policy import Policy


class PolicyRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, policy_data: dict):

        policy = Policy(**policy_data)

        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)

        return policy

    def get_by_id(self, policy_id: int, organization_id: int):

        statement = select(Policy).where(
            Policy.id == policy_id,
            Policy.organization_id == organization_id,
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id: int):

        statement = (
            select(Policy)
            .where(Policy.organization_id == organization_id)
            .order_by(Policy.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, policy: Policy, data: dict):

        for key, value in data.items():
            setattr(policy, key, value)

        self.db.commit()
        self.db.refresh(policy)

        return policy

    def delete(self, policy: Policy):

        self.db.delete(policy)
        self.db.commit()
