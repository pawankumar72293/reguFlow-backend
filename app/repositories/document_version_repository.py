
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.document_version import DocumentVersion


class DocumentVersionRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_latest(self, document_id):

        statement = (
            select(DocumentVersion)
            .where(
                DocumentVersion.document_id == document_id
            )
            .order_by(
                DocumentVersion.version_number.desc()
            )
            .limit(1)
        )

        return self.db.scalar(statement)

    def get_history(self, document_id):

        statement = (
            select(DocumentVersion)
            .where(
                DocumentVersion.document_id == document_id
            )
            .order_by(
                DocumentVersion.version_number.desc()
            )
        )

        return list(self.db.scalars(statement).all())

    def create(self, data):

        version = DocumentVersion(**data)

        self.db.add(version)
        self.db.flush()

        return version
