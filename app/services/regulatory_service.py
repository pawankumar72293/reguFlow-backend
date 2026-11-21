
from app.repositories.regulatory_repository import RegulatoryRepository

class RegulatoryService:

    def __init__(self, db):
        self.repository = RegulatoryRepository(db)

    def create_regulator(self, data):
        # if not self.repository.get_regulators():
        #     pass

        data = data.model_dump(exclude_none=True)

        data["code"] = data["code"].strip().upper()

        return self.repository.create_regulator(data)

    def list_regulators(self):
        return self.repository.get_regulators()

    def create_source(self, data):
        regulator = self.repository.get_regulator(
            data.regulator_id
        )

        if not regulator:
            raise ValueError("Regulator not found")

        return self.repository.create_source(
            data.model_dump()
        )

    def list_sources(self, regulator_id):
        if not self.repository.get_regulator(regulator_id):
            raise ValueError("Regulator not found")

        return self.repository.get_sources(regulator_id)

    def create_update(self, data):
        if not self.repository.get_regulator(data.regulator_id):
            raise ValueError("Regulator not found")

        if data.source_id:
            sources = self.repository.get_sources(
                data.regulator_id
            )

            if not any(s.id == data.source_id for s in sources):
                raise ValueError("Source does not belong to this regulator")

        return self.repository.create_update(
            data.model_dump(mode="json")
        )

    def list_updates(self, regulator_id=None):
        if regulator_id is not None:
            if not self.repository.get_regulator(regulator_id):
                raise ValueError("Regulator not found")

        return self.repository.get_updates(regulator_id)

    def get_update(self, update_id):
        update = self.repository.get_update(update_id)

        if not update:
            raise ValueError("Regulatory update not found")

        return update