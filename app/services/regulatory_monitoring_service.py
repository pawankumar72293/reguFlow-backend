import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.document_version_repository import DocumentVersionRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.regulatory_document_repository import RegulatoryDocumentRepository
from app.repositories.regulatory_source_repository import RegulatorySourceRepository
from app.services.document_version_service import DocumentVersionService
from app.services.regulatory_fetcher import RegulatoryFetcher

DEFAULT_GOVERNMENT_SOURCES: list[dict[str, Any]] = [
    {
        "name": "UK FCA Regulatory News Feed",
        "authority": "FCA",
        "jurisdiction": "United Kingdom",
        "source_type": "rss",
        "source_url": "https://www.fca.org.uk/news/rss.xml",
        "check_interval_hours": 1,
    },
    {
        "name": "USA SEC Rules & Regulations",
        "authority": "SEC",
        "jurisdiction": "United States",
        "source_type": "website",
        "source_url": "https://www.sec.gov/rules-regulations",
        "check_interval_hours": 6,
    },
    {
        "name": "USA FinCEN Regulatory Newsroom",
        "authority": "FinCEN",
        "jurisdiction": "United States",
        "source_type": "website",
        "source_url": "https://www.fincen.gov/news-room",
        "check_interval_hours": 6,
    },
    {
        "name": "European Banking Authority (EBA)",
        "authority": "EBA",
        "jurisdiction": "European Union",
        "source_type": "website",
        "source_url": "https://www.eba.europa.eu/",
        "check_interval_hours": 24,
    },
    {
        "name": "USA Federal Register API",
        "authority": "Federal Register",
        "jurisdiction": "United States",
        "source_type": "api",
        "source_url": "https://www.federalregister.gov/api/v1/documents.json?per_page=10&order=newest",
        "check_interval_hours": 1,
    },
]


class RegulatoryMonitoringService:
    """
    Coordinates scheduled monitoring of official regulatory feeds,
    SHA-256 change/version detection, original binary retention, and visual review flags.
    """

    def __init__(self, db: Session):
        self.db = db
        self.source_repo = RegulatorySourceRepository(db)
        self.doc_repo = RegulatoryDocumentRepository(db)
        self.version_repo = DocumentVersionRepository(db)
        self.version_service = DocumentVersionService(db)
        self.notification_repo = NotificationRepository(db)
        self.fetcher = RegulatoryFetcher()

    def get_presets(self) -> list[dict[str, Any]]:
        return DEFAULT_GOVERNMENT_SOURCES

    def seed_default_sources(self, organization_id: int, user_id: int) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        created_sources = []
        skipped_count = 0

        for preset in DEFAULT_GOVERNMENT_SOURCES:
            existing = self.source_repo.get_by_url(preset["source_url"], organization_id)
            if existing:
                skipped_count += 1
                continue

            source = self.source_repo.create(
                {
                    "organization_id": organization_id,
                    "name": preset["name"],
                    "authority": preset["authority"],
                    "jurisdiction": preset["jurisdiction"],
                    "source_type": preset["source_type"],
                    "source_url": preset["source_url"],
                    "check_interval_hours": preset["check_interval_hours"],
                    "next_check_at": now,
                    "created_by": user_id,
                }
            )
            created_sources.append({"id": source.id, "name": source.name, "authority": source.authority})

        return {
            "created_count": len(created_sources),
            "skipped_count": skipped_count,
            "created_sources": created_sources,
        }

    def _save_raw_file(self, raw_bytes: bytes, file_ext: str, asset_id: str) -> str:
        storage_root = Path(settings.REGULATORY_STORAGE_PATH)
        storage_root.mkdir(parents=True, exist_ok=True)
        filename = f"{asset_id}{file_ext}"
        target_path = storage_root / filename
        target_path.write_bytes(raw_bytes)
        return filename

    def _notify(
        self,
        organization_id: int,
        user_id: int,
        title: str,
        message: str,
        notification_type: str,
    ) -> None:
        try:
            self.notification_repo.create(
                {
                    "organization_id": organization_id,
                    "user_id": user_id,
                    "title": title[:250],
                    "message": message,
                    "notification_type": notification_type,
                }
            )
        except Exception:
            self.db.rollback()

    def ingest_or_update_document(
        self,
        organization_id: int,
        source_id: int,
        user_id: int,
        title: str,
        document_url: str,
        external_doc_id: str | None = None,
        fetched_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        asset_id = uuid.uuid4().hex
        assets_dir = Path(settings.REGULATORY_STORAGE_PATH) / "assets" / asset_id

        result = fetched_payload or self.fetcher.fetch_url(
            document_url,
            assets_dir=assets_dir,
        )

        new_hash = result["content_hash"]
        new_content = result.get("content") or ""
        manual_review = bool(result.get("manual_review_required", False))
        review_reason = result.get("review_reason")
        assets_json = (
            json.dumps(result.get("extracted_assets"))
            if result.get("extracted_assets")
            else None
        )

        existing_by_identity = self.doc_repo.find_existing_document(
            organization_id=organization_id,
            document_url=result["url"],
            external_doc_id=external_doc_id,
        )

        # Case 1: Identical content hash already exists
        if existing_by_identity and existing_by_identity.content_hash == new_hash:
            return {
                "status": "unchanged",
                "document_id": existing_by_identity.id,
                "version_number": existing_by_identity.version_number,
                "duplicate": True,
                "manual_review_required": existing_by_identity.manual_review_required,
            }

        duplicate_by_hash = self.doc_repo.find_by_hash(new_hash, organization_id)
        if duplicate_by_hash and not existing_by_identity:
            return {
                "status": "unchanged",
                "document_id": duplicate_by_hash.id,
                "version_number": duplicate_by_hash.version_number,
                "duplicate": True,
                "manual_review_required": duplicate_by_hash.manual_review_required,
            }

        storage_key = self._save_raw_file(
            result.get("raw_bytes") or new_content.encode("utf-8"),
            result.get("file_ext") or ".html",
            asset_id,
        )

        # Case 2: Same document ID/URL, but SHA-256 hash changed -> Rule updated!
        if existing_by_identity:
            old_version = self.version_repo.get_latest(existing_by_identity.id)
            if not old_version and existing_by_identity.content:
                self.version_service.save_version(
                    existing_by_identity.id,
                    existing_by_identity.content,
                    content_hash=existing_by_identity.content_hash,
                )
                old_version = self.version_repo.get_latest(existing_by_identity.id)

            new_version_info = self.version_service.save_version(
                existing_by_identity.id,
                new_content or f"[Binary {result['document_type']} document updated]",
                content_hash=new_hash,
            )
            new_version_num = new_version_info.get(
                "version_number",
                existing_by_identity.version_number + 1,
            )

            self.doc_repo.update(
                existing_by_identity,
                {
                    "title": title[:500],
                    "document_url": result["url"],
                    "document_type": result["document_type"],
                    "storage_key": storage_key,
                    "content": new_content,
                    "content_hash": new_hash,
                    "version_number": new_version_num,
                    "manual_review_required": manual_review,
                    "review_reason": review_reason,
                    "extracted_assets": assets_json,
                    "fetched_at": datetime.now(timezone.utc),
                },
            )

            if old_version and new_version_info.get("version_id"):
                try:
                    self.version_service.analyze_version_changes(
                        old_version.id,
                        new_version_info["version_id"],
                        organization_id,
                    )
                except Exception:
                    pass

            review_note = f" Manual review flagged: {review_reason}" if manual_review and review_reason else ""
            self._notify(
                organization_id=organization_id,
                user_id=user_id,
                title=f"Regulatory Rule Updated: {title[:180]}",
                message=(
                    f"Content hash changed for {external_doc_id or result['url']}. "
                    f"Updated to version v{new_version_num}.{review_note}"
                ),
                notification_type="critical" if manual_review else "warning",
            )

            return {
                "status": "updated",
                "document_id": existing_by_identity.id,
                "version_number": new_version_num,
                "document_type": result["document_type"],
                "duplicate": False,
                "manual_review_required": manual_review,
                "review_reason": review_reason,
            }

        # Case 3: Brand new document detected
        document = self.doc_repo.create(
            {
                "organization_id": organization_id,
                "source_id": source_id,
                "external_doc_id": external_doc_id,
                "title": title[:500],
                "document_url": result["url"],
                "document_type": result["document_type"],
                "storage_key": storage_key,
                "content": new_content,
                "content_hash": new_hash,
                "version_number": 1,
                "manual_review_required": manual_review,
                "review_reason": review_reason,
                "extracted_assets": assets_json,
            }
        )

        self.version_service.save_version(
            document.id,
            new_content or f"[Binary {result['document_type']} document captured]",
            content_hash=new_hash,
        )

        review_note = f" Manual review required: {review_reason}" if manual_review and review_reason else ""
        self._notify(
            organization_id=organization_id,
            user_id=user_id,
            title=f"New Regulatory Document: {title[:180]}",
            message=f"Captured from monitored feed ({result['url']}).{review_note}",
            notification_type="warning" if manual_review else "info",
        )

        return {
            "status": "created",
            "document_id": document.id,
            "version_number": 1,
            "document_type": result["document_type"],
            "duplicate": False,
            "manual_review_required": manual_review,
            "review_reason": review_reason,
        }

    def check_source(self, source, max_items: int = 5) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        discovered_items: list[dict[str, Any]] = []
        errors: list[str] = []

        try:
            if source.source_type == "rss":
                discovered_items = self.fetcher.fetch_rss(source.source_url, limit=max_items)
            elif source.source_type == "api" or "federalregister.gov" in source.source_url:
                discovered_items = self.fetcher.fetch_federal_register(
                    source.source_url,
                    limit=max_items,
                )
            else:
                discovered_items = self.fetcher.discover_portal_links(
                    source.source_url,
                    limit=max_items,
                )
                if not discovered_items:
                    discovered_items = [
                        {
                            "external_doc_id": source.source_url[:250],
                            "title": source.name,
                            "url": source.source_url,
                        }
                    ]
        except Exception as err:
            errors.append(f"Source discovery failed: {err}")

        new_count = 0
        updated_count = 0
        unchanged_count = 0
        manual_review_count = 0
        changed_doc_ids: list[int] = []

        for item in discovered_items[:max_items]:
            try:
                outcome = self.ingest_or_update_document(
                    organization_id=source.organization_id,
                    source_id=source.id,
                    user_id=source.created_by,
                    title=item["title"],
                    document_url=item["url"],
                    external_doc_id=item.get("external_doc_id"),
                )
                if outcome["status"] == "created":
                    new_count += 1
                    if outcome.get("document_id"):
                        changed_doc_ids.append(int(outcome["document_id"]))
                elif outcome["status"] == "updated":
                    updated_count += 1
                    if outcome.get("document_id"):
                        changed_doc_ids.append(int(outcome["document_id"]))
                else:
                    unchanged_count += 1

                if outcome.get("manual_review_required"):
                    manual_review_count += 1
            except Exception as err:
                errors.append(f"{item.get('url')}: {err}")

        auto_pipeline_runs = 0
        if getattr(settings, "ENABLE_AUTO_PIPELINE", True) and changed_doc_ids:
            from app.services.auto_pipeline_service import AutoPipelineService

            auto_service = AutoPipelineService(self.db)
            for doc_id in changed_doc_ids[:2]:
                try:
                    auto_service.run(
                        organization_id=source.organization_id,
                        user_id=source.created_by,
                        regulatory_document_id=doc_id,
                    )
                    auto_pipeline_runs += 1
                except Exception as err:
                    errors.append(f"Auto-Pipeline doc #{doc_id}: {err}")

        interval_hours = max(1, int(source.check_interval_hours or 6))
        self.source_repo.update(
            source,
            {
                "last_checked_at": now,
                "next_check_at": now + timedelta(hours=interval_hours),
            },
        )

        return {
            "source_id": source.id,
            "source_name": source.name,
            "authority": source.authority,
            "checked_at": now.isoformat(),
            "next_check_at": (now + timedelta(hours=interval_hours)).isoformat(),
            "items_scanned": len(discovered_items[:max_items]),
            "new_count": new_count,
            "updated_count": updated_count,
            "unchanged_count": unchanged_count,
            "manual_review_count": manual_review_count,
            "auto_pipeline_runs": auto_pipeline_runs,
            "errors": errors,
        }

    def run_due_checks(self, organization_id: int | None = None) -> dict[str, Any]:
        due_sources = self.source_repo.get_due_sources(organization_id)
        results = []
        for source in due_sources:
            try:
                results.append(self.check_source(source))
            except Exception as err:
                results.append(
                    {
                        "source_id": source.id,
                        "source_name": source.name,
                        "errors": [str(err)],
                    }
                )
        return {
            "sources_checked": len(results),
            "results": results,
        }
