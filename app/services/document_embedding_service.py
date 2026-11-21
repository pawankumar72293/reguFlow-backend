
from app.services.embedding_service import (
    EmbeddingService,
    MODEL_NAME,
)

from app.repositories.embedding_repository import (
    EmbeddingRepository,
)

from app.repositories.document_repository import (
    DocumentRepository,
)


class DocumentEmbeddingService:

    def __init__(self, db):
        self.db = db
        self.embedding_service = EmbeddingService()
        self.embedding_repository = EmbeddingRepository(db)
        self.document_repository = DocumentRepository(db)

    def process_document(
        self,
        document_id: int,
        organization_id: int,
    ):

        document = self.document_repository.get(
            document_id,
            organization_id,
        )

        if not document:
            raise ValueError("Document not found")

        if document.status != "extracted":
            raise ValueError("Document must be extracted first")

        chunks = self.embedding_repository.get_document_chunks(
            document_id,
            organization_id,
        )

        if not chunks:
            raise ValueError("Document chunks not found")

        texts = [chunk.content for chunk in chunks]

        vectors = self.embedding_service.generate_embeddings(texts)

        chunk_vectors = [
            (chunk.id, vector)
            for chunk, vector in zip(chunks, vectors)
        ]

        self.embedding_repository.save_embeddings(
            chunk_vectors,
            MODEL_NAME,
        )

        return {
            "document_id": document_id,
            "total_chunks": len(chunks),
            "embedded_chunks": len(vectors),
            "model": MODEL_NAME,
            "status": "embedded",
        }
