
import hashlib

import httpx
import feedparser

from bs4 import BeautifulSoup
from pypdf import PdfReader
from io import BytesIO


class RegulatoryFetcher:

    def fetch_url(self, url):

        headers = {
            "User-Agent": "ReguFlow Regulatory Research Bot/1.0"
        }

        with httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers=headers
        ) as client:

            response = client.get(url)
            response.raise_for_status()

            content_type = response.headers.get(
                "content-type", ""
            ).lower()

            if "application/pdf" in content_type:
                reader = PdfReader(
                    BytesIO(response.content)
                )

                content = "\n".join(
                    page.extract_text() or ""
                    for page in reader.pages
                )

                document_type = "pdf"

            else:
                soup = BeautifulSoup(
                    response.text,
                    "html.parser"
                )

                content = soup.get_text(
                    separator="\n",
                    strip=True
                )

                document_type = "html"

            return {
                "url": str(response.url),
                "content": content,
                "document_type": document_type,
                "content_hash": hashlib.sha256(
                    content.encode("utf-8")
                ).hexdigest()
            }

    def fetch_rss(self, feed_url):

        feed = feedparser.parse(feed_url)

        if feed.bozo:
            raise ValueError("Unable to parse RSS feed")

        return [
            {
                "title": entry.get("title"),
                "url": entry.get("link"),
                "published": entry.get("published")
            }
            for entry in feed.entries
        ]
