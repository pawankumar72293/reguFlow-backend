import hashlib
import json
from pathlib import Path
from typing import Any

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.services.pdf_analyzer import analyze_pdf_document

DEFAULT_HEADERS = {
    "User-Agent": "ReguFlow Regulatory Research Bot/1.0 (+https://reguflow.ai)"
}


class RegulatoryFetcher:

    def fetch_url(
        self,
        url: str,
        assets_dir: Path | None = None,
    ) -> dict[str, Any]:
        """
        Fetch a regulatory document (PDF, HTML, or JSON), compute SHA-256 hash,
        preserve raw bytes, and extract structured text and visual metadata.
        """
        with httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers=DEFAULT_HEADERS,
        ) as client:
            response = client.get(url)
            response.raise_for_status()

            content_type = response.headers.get("content-type", "").lower()
            raw_bytes = response.content

            if "application/pdf" in content_type or raw_bytes.startswith(b"%PDF-"):
                analysis = analyze_pdf_document(
                    file_bytes=raw_bytes,
                    assets_dir=assets_dir,
                )
                content = analysis["extracted_text"] or ""
                document_type = "pdf"
                file_ext = ".pdf"
                manual_review_required = bool(analysis["manual_review_required"])
                review_reason = analysis["review_reason"]
                extracted_assets = {
                    "total_pages": analysis["total_pages"],
                    "extracted_pages": analysis["extracted_pages"],
                    "blank_pages": analysis["blank_pages"],
                    "corrupt_pages": analysis["corrupt_pages"],
                    "image_only_pages": analysis["image_only_pages"],
                    "ocr_pages": analysis["ocr_pages"],
                    "table_pages": analysis["table_pages"],
                    "graph_pages": analysis["graph_pages"],
                    "saved_images": analysis["saved_images"],
                    "warnings": analysis["warnings"],
                }
                hash_payload = raw_bytes
            elif "application/json" in content_type:
                parsed = response.json()
                content = json.dumps(parsed, indent=2)
                document_type = "json"
                file_ext = ".json"
                manual_review_required = False
                review_reason = None
                extracted_assets = {}
                hash_payload = content.encode("utf-8")
            else:
                soup = BeautifulSoup(response.text, "html.parser")
                for tag in soup(["script", "style", "noscript"]):
                    tag.decompose()
                content = soup.get_text(separator="\n", strip=True)
                document_type = "html"
                file_ext = ".html"
                manual_review_required = False
                review_reason = None
                extracted_assets = {}
                hash_payload = content.encode("utf-8")

            return {
                "url": str(response.url),
                "content": content,
                "document_type": document_type,
                "raw_bytes": raw_bytes,
                "file_ext": file_ext,
                "content_hash": hashlib.sha256(hash_payload).hexdigest(),
                "manual_review_required": manual_review_required,
                "review_reason": review_reason,
                "extracted_assets": extracted_assets,
            }

    def fetch_rss(self, feed_url: str, limit: int = 10) -> list[dict[str, Any]]:
        """Fetch and normalize entries from a regulatory RSS/Atom feed."""
        with httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers=DEFAULT_HEADERS,
        ) as client:
            response = client.get(feed_url)
            response.raise_for_status()

        feed = feedparser.parse(response.text)
        if getattr(feed, "bozo", False) and not getattr(feed, "entries", None):
            raise ValueError("Unable to parse RSS feed")

        items: list[dict[str, Any]] = []
        for entry in (feed.entries or [])[:limit]:
            link = entry.get("link")
            if not link:
                continue
            items.append(
                {
                    "external_doc_id": entry.get("id") or entry.get("guid") or link,
                    "title": (entry.get("title") or "Regulatory Update")[:490],
                    "url": link,
                    "published": entry.get("published") or entry.get("updated"),
                    "summary": entry.get("summary", ""),
                }
            )
        return items

    def fetch_federal_register(self, api_url: str, limit: int = 10) -> list[dict[str, Any]]:
        """
        Fetch latest documents from the U.S. Federal Register REST API v1.
        """
        target_url = api_url
        if "/developers/documentation" in target_url:
            target_url = (
                f"https://www.federalregister.gov/api/v1/documents.json"
                f"?per_page={limit}&order=newest"
            )

        with httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers=DEFAULT_HEADERS,
        ) as client:
            response = client.get(target_url)
            response.raise_for_status()
            payload = response.json()

        results = payload.get("results", []) if isinstance(payload, dict) else []
        items: list[dict[str, Any]] = []
        for entry in results[:limit]:
            doc_url = entry.get("pdf_url") or entry.get("html_url")
            if not doc_url:
                continue
            items.append(
                {
                    "external_doc_id": entry.get("document_number") or doc_url,
                    "title": (entry.get("title") or "Federal Register Notice")[:490],
                    "url": doc_url,
                    "published": entry.get("publication_date"),
                    "summary": entry.get("abstract") or "",
                }
            )
        return items

    def discover_portal_links(self, page_url: str, limit: int = 5) -> list[dict[str, Any]]:
        """
        Discover regulatory rule/PDF links from an HTML portal page (e.g., SEC, FinCEN, EBA).
        """
        from urllib.parse import urljoin, urlparse

        with httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers=DEFAULT_HEADERS,
        ) as client:
            response = client.get(page_url)
            response.raise_for_status()

        base_host = urlparse(str(response.url)).hostname
        soup = BeautifulSoup(response.text, "html.parser")
        keywords = ("rule", "regulation", "guideline", "release", "advisory", "guidance", ".pdf")

        discovered: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if not href or href.startswith("#") or href.startswith("mailto:"):
                continue

            full_url = urljoin(str(response.url), href)
            parsed = urlparse(full_url)
            if parsed.scheme not in ("http", "https"):
                continue
            if base_host and parsed.hostname != base_host:
                continue
            if full_url in seen_urls or full_url.rstrip("/") == str(response.url).rstrip("/"):
                continue

            text = " ".join(anchor.get_text(" ", strip=True).split())
            lower_combined = f"{full_url.lower()} {text.lower()}"
            if len(text) < 12 and ".pdf" not in full_url.lower():
                continue
            if not any(kw in lower_combined for kw in keywords):
                continue

            seen_urls.add(full_url)
            discovered.append(
                {
                    "external_doc_id": full_url[:250],
                    "title": (text or Path(parsed.path).name or "Regulatory Release")[:490],
                    "url": full_url,
                    "published": None,
                    "summary": "",
                }
            )
            if len(discovered) >= limit:
                break

        return discovered
