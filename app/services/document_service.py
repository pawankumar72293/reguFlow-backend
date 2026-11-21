
import hashlib
import uuid
from pathlib import Path

import fitz

from app.core.config import settings
from app.models.document import Document
from app.repositories.document_repository import DocumentRepository


class DocumentService:

    def __init__(self, db):
        self.repository = DocumentRepository(db)

    def upload(self, file_bytes, filename, organization_id, user_id):

        if not file_bytes:
            raise ValueError("Empty file")

        if len(file_bytes) > settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
            raise ValueError("File size limit exceeded")

        if not file_bytes.startswith(b"%PDF-"):
            raise ValueError("Only valid PDF files are allowed")

        storage_dir = Path(settings.DOCUMENT_STORAGE_PATH)
        storage_dir.mkdir(parents=True, exist_ok=True)

        storage_key = f"{uuid.uuid4().hex}.pdf"
        file_path = storage_dir / storage_key

        checksum = hashlib.sha256(file_bytes).hexdigest()

        try:
            # Validate PDF before storing it.
            with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
                if pdf.page_count == 0:
                    raise ValueError("PDF has no pages")

            file_path.write_bytes(file_bytes)

            document = Document(
                organization_id=organization_id,
                uploaded_by_user_id=user_id,
                title=Path(filename).stem[:255],
                original_filename=Path(filename).name[:255],
                storage_key=storage_key,
                mime_type="application/pdf",
                file_size=len(file_bytes),
                checksum=checksum,
                status="uploaded",
            )

            return self.repository.create(document, storage_key)

        except Exception:
            file_path.unlink(missing_ok=True)
            raise

    def extract_text(self, document):

        file_path = Path(settings.DOCUMENT_STORAGE_PATH) / document.storage_key

        if not file_path.is_file():
            raise ValueError("Stored document file not found")

        try:
            with fitz.open(file_path) as pdf:
                pages = []

                for page in pdf:
                    pages.append(page.get_text())

                extracted_text = "\n".join(pages).strip()

            if not extracted_text:
                self.repository.update_status(document, "extraction_failed")
                raise ValueError(
                    "No text found. This may be a scanned PDF requiring OCR."
                )

            self.repository.update_status(
                document,
                "extracted",
                extracted_text
            )

            return document

        except ValueError:
            raise
        except Exception:
            self.repository.update_status(document, "extraction_failed")
            raise ValueError("PDF text extraction failed")

    def delete_document(self, document):

        file_path = Path(settings.DOCUMENT_STORAGE_PATH) / document.storage_key

        self.repository.delete(document)
        file_path.unlink(missing_ok=True)
