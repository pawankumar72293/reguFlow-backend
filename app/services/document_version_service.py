
import hashlib
import difflib

from sqlalchemy.orm import Session

from app.repositories.document_version_repository import (
    DocumentVersionRepository
)
from app.repositories.regulatory_document_repository import (
    RegulatoryDocumentRepository
)


class DocumentVersionService:

    def __init__(self, db: Session):
        self.db = db
        self.version_repo = DocumentVersionRepository(db)
        self.document_repo = RegulatoryDocumentRepository(db)

    def save_version(self, document_id, new_content):

        document = self.db.get(
            __import__(
                "app.models.regulatory_document",
                fromlist=["RegulatoryDocument"]
            ).RegulatoryDocument,
            document_id
        )

        if not document:
            raise ValueError("Document not found")

        content_hash = hashlib.sha256(
            new_content.encode("utf-8")
        ).hexdigest()

        latest = self.version_repo.get_latest(document_id)

        if latest and latest.content_hash == content_hash:
            return {
                "message": "No changes detected",
                "change_type": "unchanged",
                "version_number": latest.version_number
            }

        if latest:
            version_number = latest.version_number + 1
            change_type = "updated"
        else:
            version_number = 1
            change_type = "initial"

        version = self.version_repo.create({
            "document_id": document_id,
            "version_number": version_number,
            "content": new_content,
            "content_hash": content_hash,
            "change_type": change_type
        })

        document.content = new_content
        document.content_hash = content_hash

        self.db.commit()
        self.db.refresh(version)

        return {
            "message": "Document version saved",
            "version_id": version.id,
            "version_number": version.version_number,
            "change_type": change_type
        }

    def compare_versions(self, old_version_id, new_version_id):

        from app.models.document_version import DocumentVersion

        old_version = self.db.get(
            DocumentVersion, old_version_id
        )
        new_version = self.db.get(
            DocumentVersion, new_version_id
        )

        if not old_version or not new_version:
            raise ValueError("Version not found")

        if old_version.document_id != new_version.document_id:
            raise ValueError("Versions belong to different documents")

        old_lines = [
            line.strip()
            for line in old_version.content.splitlines()
            if line.strip()
        ]

        new_lines = [
            line.strip()
            for line in new_version.content.splitlines()
            if line.strip()
        ]

        matcher = difflib.SequenceMatcher(
            None, old_lines, new_lines
        )

        changes = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():

            if tag == "equal":
                continue

            if tag == "insert":
                change_type = "added"
            elif tag == "delete":
                change_type = "removed"
            else:
                change_type = "modified"

            changes.append({
                "change_type": change_type,
                "old_text": "\n".join(old_lines[i1:i2]),
                "new_text": "\n".join(new_lines[j1:j2])
            })

        return {
            "document_id": old_version.document_id,
            "old_version": old_version.version_number,
            "new_version": new_version.version_number,
            "total_changes": len(changes),
            "changes": changes
        }
    
    def analyze_version_changes(
        self,
        old_version_id: int,
        new_version_id: int
    ):
        from app.services.gemini_service import GeminiService

        # Step 1: Compare document versions
        comparison = self.compare_versions(
            old_version_id,
            new_version_id
        )

        changes = comparison["changes"]

        # Step 2: Send changes to Gemini
        gemini_service = GeminiService(self.db)

        analyzed_changes = (
            gemini_service.classify_regulatory_changes(
                changes
            )
        )

        # Step 3: Return combined result
        return {
            **comparison,
            "ai_analyzed": True,
            "analyzed_changes": analyzed_changes
        }
