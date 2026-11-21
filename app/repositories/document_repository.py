
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentVersion


class DocumentRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, document, storage_key):
        self.db.add(document)
        self.db.flush()

        version = DocumentVersion(
            document_id=document.id,
            version_number=1,
            storage_key=storage_key,
            checksum=document.checksum,
            file_size=document.file_size,
            uploaded_by_user_id=document.uploaded_by_user_id,
        )

        self.db.add(version)
        self.db.commit()
        self.db.refresh(document)

        return document

    def get(self, document_id, organization_id):
        statement = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id
        )
        return self.db.scalar(statement)

    def list(self, organization_id):
        statement = (
            select(Document)
            .where(Document.organization_id == organization_id)
            .order_by(Document.created_at.desc())
        )
        return list(self.db.scalars(statement).all())

    def update_status(self, document, status, extracted_text=None):
        document.status = status

        if extracted_text is not None:
            document.extracted_text = extracted_text

        self.db.commit()
        self.db.refresh(document)

        return document

    def get_versions(self, document_id):
        statement = (
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
        return list(self.db.scalars(statement).all())

    def delete(self, document):
        self.db.delete(document)
        self.db.commit()
