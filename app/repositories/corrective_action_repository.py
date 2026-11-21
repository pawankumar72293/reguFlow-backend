
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.corrective_action import CorrectiveAction


class CorrectiveActionRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):

        action = CorrectiveAction(**data)

        self.db.add(action)
        self.db.commit()
        self.db.refresh(action)

        return action

    def get_by_id(self, action_id, organization_id):

        statement = select(CorrectiveAction).where(
            CorrectiveAction.id == action_id,
            CorrectiveAction.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(CorrectiveAction)
            .where(
                CorrectiveAction.organization_id == organization_id
            )
            .order_by(CorrectiveAction.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, action, data):

        for key, value in data.items():
            setattr(action, key, value)

        self.db.commit()
        self.db.refresh(action)

        return action
