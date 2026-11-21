
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.approval import Approval


class ApprovalRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):

        approval = Approval(**data)

        self.db.add(approval)
        self.db.commit()
        self.db.refresh(approval)

        return approval

    def get_by_id(self, approval_id, organization_id):

        statement = select(Approval).where(
            Approval.id == approval_id,
            Approval.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(Approval)
            .where(
                Approval.organization_id == organization_id
            )
            .order_by(Approval.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, approval, data):

        for key, value in data.items():
            setattr(approval, key, value)

        self.db.commit()
        self.db.refresh(approval)

        return approval
