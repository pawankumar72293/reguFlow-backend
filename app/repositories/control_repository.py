
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.control import Control


class ControlRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: dict):

        control = Control(**data)

        self.db.add(control)
        self.db.commit()
        self.db.refresh(control)

        return control

    def get_by_id(self, control_id, organization_id):

        statement = select(Control).where(
            Control.id == control_id,
            Control.organization_id == organization_id
        )

        return self.db.scalar(statement)

    def get_all(self, organization_id):

        statement = select(Control).where(
            Control.organization_id == organization_id
        ).order_by(Control.created_at.desc())

        return list(self.db.scalars(statement).all())

    def update(self, control, data):

        for key, value in data.items():
            setattr(control, key, value)

        self.db.commit()
        self.db.refresh(control)

        return control

    def delete(self, control):

        self.db.delete(control)
        self.db.commit()
