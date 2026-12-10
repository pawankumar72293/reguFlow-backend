from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.regulatory_document import RegulatoryDocument


class RegulatoryDocumentRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):
        document = RegulatoryDocument(**data)
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def get_by_id(self, document_id, organization_id):
        statement = select(RegulatoryDocument).where(
            RegulatoryDocument.id == document_id,
            RegulatoryDocument.organization_id == organization_id,
        )
        return self.db.scalar(statement)

    def get_all(self, organization_id):
        statement = (
            select(RegulatoryDocument)
            .where(RegulatoryDocument.organization_id == organization_id)
            .order_by(RegulatoryDocument.fetched_at.desc())
        )
        return list(self.db.scalars(statement).all())

    def find_by_hash(self, content_hash, organization_id):
        statement = select(RegulatoryDocument).where(
            RegulatoryDocument.content_hash == content_hash,
            RegulatoryDocument.organization_id == organization_id,
        )
        return self.db.scalar(statement)

    def find_existing_document(
        self,
        organization_id: int,
        document_url: str,
        external_doc_id: str | None = None,
    ):
        conditions = [RegulatoryDocument.document_url == document_url]
        if external_doc_id:
            conditions.append(RegulatoryDocument.external_doc_id == external_doc_id)

        statement = (
            select(RegulatoryDocument)
            .where(
                RegulatoryDocument.organization_id == organization_id,
                or_(*conditions),
            )
            .order_by(RegulatoryDocument.id.desc())
        )
        return self.db.scalar(statement)

    def update(self, document, data):
        for key, value in data.items():
            setattr(document, key, value)
        self.db.commit()
        self.db.refresh(document)
        return document
