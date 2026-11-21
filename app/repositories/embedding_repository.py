
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk


class EmbeddingRepository:

    def __init__(self, db: Session):
        self.db = db

    def save_embeddings(
        self,
        chunk_vectors: list[tuple[int, list[float]]],
        model_name: str,
    ):

        for chunk_id, vector in chunk_vectors:

            statement = (
                update(DocumentChunk)
                .where(DocumentChunk.id == chunk_id)
                .values(
                    embedding=vector,
                    embedding_model=model_name,
                )
            )

            self.db.execute(statement)

        self.db.commit()

    def get_document_chunks(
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
