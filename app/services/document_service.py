import hashlib
import uuid
from pathlib import Path

import fitz

from app.core.config import settings
from app.models.document import Document
from app.repositories.document_repository import DocumentRepository
from app.services.pdf_analyzer import analyze_pdf_document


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
            with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
                if getattr(pdf, "needs_pass", False):
                    raise ValueError("Password-protected or encrypted PDFs are not supported")

                if pdf.page_count == 0:
                    raise ValueError("PDF has no pages")

                readable_pages = 0
                for idx in range(pdf.page_count):
                    try:
                        _ = pdf[idx]
                        readable_pages += 1
                    except Exception:
                        continue

                if readable_pages == 0:
                    raise ValueError("PDF is completely corrupted and has no readable pages")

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

        except ValueError:
            file_path.unlink(missing_ok=True)
            raise
        except Exception as error:
            file_path.unlink(missing_ok=True)
            raise ValueError(f"Invalid or corrupted PDF file: {error}") from error

    def extract_text(self, document):

        storage_root = Path(settings.DOCUMENT_STORAGE_PATH)
        file_path = storage_root / document.storage_key

        if not file_path.is_file():
            raise ValueError("Stored document file not found")

        assets_dir = storage_root / "assets" / Path(document.storage_key).stem

        try:
            analysis = analyze_pdf_document(
                file_path=file_path,
                assets_dir=assets_dir,
            )

            extracted_text = analysis["extracted_text"]
            if not extracted_text:
                self.repository.update_status(document, "extraction_failed")
                reasons = []
                if analysis["blank_pages"]:
                    reasons.append(f"blank: {len(analysis['blank_pages'])}")
                if analysis["corrupt_pages"]:
                    reasons.append(f"corrupt: {len(analysis['corrupt_pages'])}")
                if analysis["skipped_image_pages"]:
                    reasons.append(
                        f"image/scanned requiring OCR: {len(analysis['skipped_image_pages'])}"
                    )
                detail = ", ".join(reasons) if reasons else "no readable text found"
                raise ValueError(
                    f"Could not extract readable text from any of the {analysis['total_pages']} pages ({detail})."
                )

            self.repository.update_status(
                document,
                "extracted",
                extracted_text,
            )

            document.extraction_report = {
                key: value
                for key, value in analysis.items()
                if key != "extracted_text"
            }

            return document

        except ValueError:
            raise
        except Exception as error:
            self.repository.update_status(document, "extraction_failed")
            raise ValueError(f"PDF text extraction failed: {error}") from error

    def delete_document(self, document):

        file_path = Path(settings.DOCUMENT_STORAGE_PATH) / document.storage_key

        self.repository.delete(document)
        file_path.unlink(missing_ok=True)
