import re
from pathlib import Path
from typing import Any

import fitz

from app.core.config import settings

MAX_VISION_OCR_PAGES = 5


def clean_text(text: str) -> str:
    """Normalize horizontal whitespace while keeping paragraph breaks."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    collapsed = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def alnum_count(text: str) -> int:
    return sum(1 for ch in text if ch.isalnum())


def extract_tables_markdown(page) -> list[str]:
    """Extract structured tables from a PDF page into Markdown format."""
    markdown_tables: list[str] = []
    if not hasattr(page, "find_tables"):
        return markdown_tables

    try:
        table_finder = page.find_tables()
        tables = getattr(table_finder, "tables", []) or []
        for table in tables:
            rows = table.extract()
            if not rows:
                continue

            cleaned_rows: list[list[str]] = []
            for row in rows:
                cells = [
                    re.sub(r"\s+", " ", (cell or "")).strip().replace("|", "\\|")
                    for cell in row
                ]
                if any(cells):
                    cleaned_rows.append(cells)

            if len(cleaned_rows) < 2:
                continue

            col_count = max(len(r) for r in cleaned_rows)
            normalized = [r + [""] * (col_count - len(r)) for r in cleaned_rows]

            header = "| " + " | ".join(normalized[0]) + " |"
            separator = "| " + " | ".join(["---"] * col_count) + " |"
            body = ["| " + " | ".join(r) + " |" for r in normalized[1:]]
            markdown_tables.append("\n".join([header, separator, *body]))
    except Exception:
        return markdown_tables

    return markdown_tables


def has_valid_gemini_key() -> bool:
    key = (settings.gemini_api_key or "").strip()
    return bool(key and key != "your_actual_api_key")


def _save_page_images(pdf, page, page_number: int, assets_dir: Path | None) -> list[dict[str, Any]]:
    """Save embedded raster images from a page and return metadata references."""
    saved: list[dict[str, Any]] = []
    images = page.get_images(full=True) or []
    if not images or assets_dir is None:
        return [{"page": page_number, "xref": img[0]} for img in images]

    assets_dir.mkdir(parents=True, exist_ok=True)
    for img_idx, img in enumerate(images, start=1):
        xref = img[0]
        try:
            extracted = pdf.extract_image(xref)
            img_bytes = extracted.get("image")
            ext = extracted.get("ext", "png")
            if not img_bytes:
                continue
            filename = f"page_{page_number}_img_{img_idx}.{ext}"
            out_path = assets_dir / filename
            out_path.write_bytes(img_bytes)
            saved.append(
                {
                    "page": page_number,
                    "xref": xref,
                    "ext": ext,
                    "path": str(out_path),
                    "width": extracted.get("width"),
                    "height": extracted.get("height"),
                }
            )
        except Exception:
            saved.append({"page": page_number, "xref": xref})

    return saved


def analyze_pdf_document(
    file_path: Path | None = None,
    file_bytes: bytes | None = None,
    assets_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Analyze a PDF page-by-page, preserving resilient extraction across blank,
    corrupt, image, table, and graph/diagram pages.
    """
    if file_path is None and file_bytes is None:
        raise ValueError("Either file_path or file_bytes must be provided")

    blank_pages: list[int] = []
    corrupt_pages: list[int] = []
    image_only_pages: list[int] = []
    ocr_pages: list[int] = []
    skipped_image_pages: list[int] = []
    pages_with_images: list[int] = []
    table_pages: list[int] = []
    graph_pages: list[int] = []
    extracted_page_nums: list[int] = []
    page_sections: list[str] = []
    saved_images: list[dict[str, Any]] = []
    low_confidence_reasons: list[str] = []

    ocr_attempts = 0
    gemini_service = None
    if has_valid_gemini_key():
        try:
            from app.services.gemini_service import GeminiService
            gemini_service = GeminiService()
        except Exception:
            gemini_service = None

    open_target = (
        fitz.open(file_path)
        if file_path is not None
        else fitz.open(stream=file_bytes, filetype="pdf")
    )

    with open_target as pdf:
        total_pages = pdf.page_count

        for page_number in range(1, total_pages + 1):
            try:
                page = pdf[page_number - 1]
                raw_text = page.get_text("text") or ""
                cleaned = clean_text(raw_text)
                images = page.get_images(full=True) or []
                drawings = page.get_drawings() or []
                tables_md = extract_tables_markdown(page)
            except Exception:
                corrupt_pages.append(page_number)
                continue

            has_images = len(images) > 0
            has_graph_drawings = len(drawings) >= 15
            text_chars = alnum_count(cleaned)

            if has_images:
                saved_images.extend(_save_page_images(pdf, page, page_number, assets_dir))

            if tables_md:
                table_pages.append(page_number)
            if has_graph_drawings:
                graph_pages.append(page_number)

            parts: list[str] = []
            if cleaned:
                parts.append(cleaned)
            if tables_md:
                parts.append("[Structured Tables]\n" + "\n\n".join(tables_md))

            if text_chars < 25 and (has_images or has_graph_drawings):
                image_only_pages.append(page_number)
                ocr_text = ""
                confident = False

                if gemini_service is not None and ocr_attempts < MAX_VISION_OCR_PAGES:
                    ocr_attempts += 1
                    try:
                        pix = page.get_pixmap(dpi=150)
                        analysis = gemini_service.analyze_visual_page(
                            pix.tobytes("png"),
                            page_number,
                        )
                        ocr_text = clean_text(analysis.get("text", ""))
                        confident = bool(analysis.get("confident", True))
                        if not confident and analysis.get("reason"):
                            low_confidence_reasons.append(analysis["reason"])
                    except Exception:
                        ocr_text = ""
                        confident = False

                if ocr_text:
                    ocr_pages.append(page_number)
                    parts.append(f"[OCR / Visual Extraction]\n{ocr_text}")
                    if not confident:
                        low_confidence_reasons.append(
                            f"Page {page_number} visual interpretation flagged for manual verification."
                        )
                elif not tables_md and not cleaned:
                    skipped_image_pages.append(page_number)
                    low_confidence_reasons.append(
                        f"Page {page_number} contains image/diagram content that could not be extracted automatically."
                    )
                    continue
            else:
                if has_images:
                    pages_with_images.append(page_number)

            combined_text = "\n\n".join(parts).strip()
            if alnum_count(combined_text) < 3 and not tables_md:
                blank_pages.append(page_number)
                continue

            if has_graph_drawings:
                combined_text += (
                    f"\n\n[Visual Note: Page {page_number} contains charts/diagrams; "
                    f"labels and surrounding text were preserved.]"
                )
                if page_number not in ocr_pages and gemini_service is None:
                    low_confidence_reasons.append(
                        f"Page {page_number} contains vector charts/diagrams requiring manual visual check."
                    )

            extracted_page_nums.append(page_number)
            page_sections.append(f"--- Page {page_number} ---\n{combined_text}")

    warnings: list[str] = []
    if blank_pages:
        warnings.append(f"Skipped blank page(s): {', '.join(map(str, blank_pages))}")
    if corrupt_pages:
        warnings.append(f"Skipped corrupt page(s): {', '.join(map(str, corrupt_pages))}")
    if skipped_image_pages:
        warnings.append(
            f"Image-only/scanned page(s) skipped (no OCR text extracted): {', '.join(map(str, skipped_image_pages))}"
        )
    if ocr_pages:
        warnings.append(f"OCR vision extraction applied on page(s): {', '.join(map(str, ocr_pages))}")
    if pages_with_images:
        warnings.append(
            f"Embedded image(s) detected alongside text on page(s): {', '.join(map(str, pages_with_images))}"
        )
    if table_pages:
        warnings.append(f"Structured Markdown tables extracted on page(s): {', '.join(map(str, table_pages))}")
    if graph_pages:
        warnings.append(f"Vector graphs/charts detected on page(s): {', '.join(map(str, graph_pages))}")

    manual_review_required = bool(
        low_confidence_reasons or corrupt_pages or skipped_image_pages
    )
    review_reasons = list(dict.fromkeys(low_confidence_reasons))
    if corrupt_pages:
        review_reasons.append(
            f"Corrupt page(s) skipped during extraction: {', '.join(map(str, corrupt_pages))}"
        )

    return {
        "extracted_text": "\n\n".join(page_sections),
        "total_pages": total_pages,
        "extracted_pages": len(extracted_page_nums),
        "blank_pages": blank_pages,
        "corrupt_pages": corrupt_pages,
        "image_only_pages": image_only_pages,
        "ocr_pages": ocr_pages,
        "skipped_image_pages": skipped_image_pages,
        "pages_with_images": pages_with_images,
        "table_pages": table_pages,
        "graph_pages": graph_pages,
        "saved_images": saved_images,
        "warnings": warnings,
        "manual_review_required": manual_review_required,
        "review_reason": "; ".join(review_reasons) if review_reasons else None,
    }
