
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.control_test import ControlTest


class ControlTestRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict):

        test = ControlTest(**data)

        self.db.add(test)
        self.db.commit()
        self.db.refresh(test)

        return test

    def get_by_id(self, test_id, organization_id):

        statement = select(ControlTest).where(
            ControlTest.id == test_id,
            ControlTest.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = (
            select(ControlTest)
            .where(
                ControlTest.organization_id == organization_id
            )
            .order_by(ControlTest.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(self, test, data):

        for key, value in data.items():
            setattr(test, key, value)

        self.db.commit()
        self.db.refresh(test)

        return test
