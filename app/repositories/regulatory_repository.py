
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.regulatory import (
    Regulator,
    RegulatorySource,
    RegulatoryUpdate,
)

class RegulatoryRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_regulator(self, data: dict):
        regulator = Regulator(**data)
        self.db.add(regulator)
        self.db.commit()
        self.db.refresh(regulator)
        return regulator

    def get_regulators(self):
        statement = select(Regulator).order_by(Regulator.name)
        return list(self.db.scalars(statement).all())

    def get_regulator(self, regulator_id: int):
        return self.db.get(Regulator, regulator_id)

    def create_source(self, data: dict):
        source = RegulatorySource(**data)
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

    def get_sources(self, regulator_id: int):
        statement = select(RegulatorySource).where(
            RegulatorySource.regulator_id == regulator_id
        )
        return list(self.db.scalars(statement).all())

    def create_update(self, data: dict):
        update = RegulatoryUpdate(**data)
        self.db.add(update)
        self.db.commit()
        self.db.refresh(update)
        return update

    def get_updates(self, regulator_id: int | None = None):
        statement = select(RegulatoryUpdate)

        if regulator_id is not None:
            statement = statement.where(
                RegulatoryUpdate.regulator_id == regulator_id
            )

        statement = statement.order_by(
            RegulatoryUpdate.created_at.desc()
        )

        return list(self.db.scalars(statement).all())

    def get_update(self, update_id: int):
        return self.db.get(RegulatoryUpdate, update_id)