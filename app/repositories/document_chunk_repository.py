
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk


class DocumentChunkRepository:

    def __init__(self, db: Session):
        self.db = db

    def replace_chunks(
        self,
        document_id: int,
        organization_id: int,
        chunks: list[str],
    ):

        self.db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.organization_id == organization_id,
            )
        )

        records = []

        for index, content in enumerate(chunks):

            records.append(
                DocumentChunk(
                    document_id=document_id,
                    organization_id=organization_id,
                    chunk_index=index,
                    content=content,
                    character_count=len(content),
                )
            )

        self.db.add_all(records)
        self.db.commit()

        return records

    def get_chunks(
        self,
        document_id: int,
        organization_id: int,
    ):

        statement = (
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.organization_id == organization_id,
            )
            .order_by(DocumentChunk.chunk_index)
        )

        return list(self.db.scalars(statement).all())
