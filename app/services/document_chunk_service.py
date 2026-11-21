
from app.repositories.document_repository import DocumentRepository
from app.repositories.document_chunk_repository import DocumentChunkRepository
from app.services.chunking_service import ChunkingService


class DocumentChunkService:

    def __init__(self, db):
        self.db = db
        self.document_repository = DocumentRepository(db)
        self.chunk_repository = DocumentChunkRepository(db)
        self.chunking_service = ChunkingService(
            chunk_size=1200,
            chunk_overlap=200,
        )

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
            raise ValueError(
                "Document must be extracted before chunking"
            )

        if not document.extracted_text:
            raise ValueError("Extracted text is empty")

        chunks = self.chunking_service.split_text(
            document.extracted_text
        )

        if not chunks:
            raise ValueError("No chunks generated")

        records = self.chunk_repository.replace_chunks(
            document_id=document.id,
            organization_id=organization_id,
            chunks=chunks,
        )

        return {
            "document_id": document.id,
            "total_chunks": len(records),
            "status": "chunked",
        }

    def get_document_chunks(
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

        return self.chunk_repository.get_chunks(
            document_id,
            organization_id,
        )
