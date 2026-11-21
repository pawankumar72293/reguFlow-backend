
from app.services.vector_search_service import VectorSearchService
from app.services.gemini_service import GeminiService

class RAGService:

    def __init__(self, db):
        self.vector_search = VectorSearchService(db)
        self.gemini = GeminiService()

    def ask(
        self,
        question: str,
        organization_id: int,
        limit: int = 5,
    ):

        results = self.vector_search.search(
            query=question,
            organization_id=organization_id,
            limit=limit,
        )

        if not results:
            return {
                "question": question,
                "answer": "No relevant regulatory information found.",
                "sources": [],
                "status": "no_sources",
            }

        context_parts = []
        sources = []

        for index, result in enumerate(results, start=1):

            source_id = f"S{index}"

            context_parts.append(
                f"""
SOURCE ID: {source_id}
Document ID: {result['document_id']}
Chunk ID: {result['chunk_id']}
Content:
{result['content']}
"""
            )

            sources.append({
                "source_id": source_id,
                "document_id": result["document_id"],
                "chunk_id": result["chunk_id"],
                "chunk_index": result["chunk_index"],
                "similarity": result["similarity"],
            })

        context = "\n".join(context_parts)

        answer = self.gemini.generate_answer(
            question=question,
            context=context,
        )

        return {
            "question": question,
            "answer": answer,
            "sources": sources,
            "status": "success",
        }