
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk
from app.services.embedding_service import EmbeddingService


class VectorSearchService:

    def __init__(self, db: Session):
        self.db = db
        self.embedding_service = EmbeddingService()

    def search(
        self,
        query: str,
        organization_id: int,
        limit: int = 5,
    ):

        if not query.strip():
            raise ValueError("Search query cannot be empty")

        if limit < 1 or limit > 20:
            raise ValueError("Limit must be between 1 and 20")

        query_vector = self.embedding_service.generate_embedding(
            query
        )

        distance = DocumentChunk.embedding.cosine_distance(
            query_vector
        ).label("distance")

        statement = (
            select(DocumentChunk, distance)
            .where(
                DocumentChunk.organization_id == organization_id,
                DocumentChunk.embedding.is_not(None),
            )
            .order_by(distance)
            .limit(limit)
        )

        results = self.db.execute(statement).all()

        return [
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "similarity": round(1 - float(distance_value), 4),
            }
            for chunk, distance_value in results
        ]
