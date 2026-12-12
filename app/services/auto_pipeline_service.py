from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gap import Gap
from app.models.organization import Organization
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.document_chunk_repository import DocumentChunkRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.obligation_repository import ObligationRepository
from app.repositories.policy_mapping_repository import PolicyMappingRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.regulatory_document_repository import (
    RegulatoryDocumentRepository,
)
from app.services.document_chunk_service import DocumentChunkService
from app.services.document_embedding_service import DocumentEmbeddingService
from app.services.document_service import DocumentService
from app.services.gap_detection_service import GapDetectionService
from app.services.gemini_service import GeminiRateLimitError
from app.services.obligation_extraction_service import (
    ObligationExtractionService,
)
from app.services.policy_mapping_ai_service import PolicyMappingAIService


MAX_AUTO_OBLIGATIONS_PER_RUN = 6
MAX_POLICIES_PER_OBLIGATION = 2


class AutoPipelineService:
    """
    Zango-style end-to-end compliance pipeline orchestrator:
    Document Prep -> Obligation Extraction (Pending Review) ->
    AI Policy Mapping (Pending Review) -> AI Gap Detection -> Audit & Alert.
    Human compliance officers still perform final sign-off on all outputs.
    """

    def __init__(self, db: Session):
        self.db = db

    def _prepare_uploaded_document(self, document_id: int, organization_id: int) -> None:
        doc_repo = DocumentRepository(self.db)
        doc = doc_repo.get(document_id, organization_id)
        if not doc:
            raise ValueError("Document not found")

        if doc.status in ("uploaded", "extraction_failed"):
            doc = DocumentService(self.db).extract_text(doc)

        chunk_repo = DocumentChunkRepository(self.db)
        chunks = chunk_repo.get_chunks(document_id, organization_id)
        if not chunks:
            DocumentChunkService(self.db).process_document(
                document_id, organization_id
            )
            chunks = chunk_repo.get_chunks(document_id, organization_id)

        if any(chunk.embedding is None for chunk in chunks):
            DocumentEmbeddingService(self.db).process_document(
                document_id, organization_id
            )

    def run(
        self,
        *,
        organization_id: int,
        user_id: int,
        document_id: int | None = None,
        regulatory_document_id: int | None = None,
        max_obligations: int = MAX_AUTO_OBLIGATIONS_PER_RUN,
    ) -> dict[str, Any]:
        if not document_id and not regulatory_document_id:
            raise ValueError("Provide either document_id or regulatory_document_id")

        org = self.db.get(Organization, organization_id)
        if not org:
            raise ValueError("Organization not found")

        resource_name = ""
        extraction_res: dict[str, Any]
        extraction_service = ObligationExtractionService(self.db)

        if document_id:
            self._prepare_uploaded_document(document_id, organization_id)
            doc = DocumentRepository(self.db).get(document_id, organization_id)
            resource_name = doc.original_filename if doc else f"Document #{document_id}"
            extraction_res = extraction_service.extract(document_id, organization_id)
        else:
            assert regulatory_document_id is not None
            reg_doc = RegulatoryDocumentRepository(self.db).get_by_id(
                regulatory_document_id, organization_id
            )
            if not reg_doc:
                raise ValueError("Regulatory document not found")
            resource_name = reg_doc.title
            extraction_res = extraction_service.extract_from_regulatory_document(
                regulatory_document_id, organization_id
            )

        all_org_obligations = ObligationRepository(self.db).get_by_organization(
            organization_id
        )
        doc_obligations = [
            o
            for o in all_org_obligations
            if (document_id and o.document_id == document_id)
            or (
                regulatory_document_id
                and o.regulatory_document_id == regulatory_document_id
            )
        ]

        target_obligations = doc_obligations[: max(1, max_obligations)]

        policies = PolicyRepository(self.db).get_all(organization_id)
        active_policies = [p for p in policies if p.status == "active"] or policies
        target_policies = active_policies[:MAX_POLICIES_PER_OBLIGATION]

        mapping_repo = PolicyMappingRepository(self.db)
        existing_pairs = {
            (m.obligation_id, m.policy_id)
            for m in mapping_repo.get_all(organization_id)
        }

        mappings_created = 0
        gaps_detected = 0
        warnings: list[str] = []
        rate_limited = bool(extraction_res.get("partial"))

        if target_policies and target_obligations:
            mapping_ai = PolicyMappingAIService(self.db)
            for obl in target_obligations:
                if rate_limited:
                    break
                for pol in target_policies:
                    if (obl.id, pol.id) in existing_pairs:
                        continue
                    try:
                        suggestion = mapping_ai.suggest_mapping(
                            organization_id, obl.id, pol.id
                        )
                        mapping_repo.create(suggestion)
                        existing_pairs.add((obl.id, pol.id))
                        mappings_created += 1
                    except GeminiRateLimitError as err:
                        rate_limited = True
                        warnings.append(str(err))
                        break
                    except ValueError as err:
                        warnings.append(f"Policy mapping skipped for OBL-{obl.id}: {err}")

        existing_gap_obl_ids = set(
            self.db.scalars(
                select(Gap.obligation_id).where(Gap.organization_id == organization_id)
            ).all()
        )
        if target_obligations and not rate_limited:
            gap_service = GapDetectionService(self.db)
            for obl in target_obligations:
                if obl.id in existing_gap_obl_ids:
                    continue
                try:
                    gap_res = gap_service.detect(organization_id, obl.id, user_id)
                    if gap_res.get("status") == "gap_detected":
                        gaps_detected += 1
                        existing_gap_obl_ids.add(obl.id)
                except GeminiRateLimitError as err:
                    rate_limited = True
                    warnings.append(str(err))
                    break
                except ValueError as err:
                    warnings.append(f"Gap check skipped for OBL-{obl.id}: {err}")

        obligations_extracted = int(extraction_res.get("total_obligations") or 0)
        scope_note = (
            f" Scope: {org.regulated_scope}."
            if org.regulated_scope
            else ""
        )
        summary_msg = (
            f"Auto-Pipeline processed '{resource_name}': "
            f"{obligations_extracted} new obligation(s) (Pending Review), "
            f"{mappings_created} AI policy mapping(s), and {gaps_detected} compliance gap(s) detected."
            f"{scope_note}"
        )

        AuditLogRepository(self.db).record(
            organization_id=organization_id,
            user_id=user_id,
            actor_name="ReguFlow Autonomous Engine",
            actor_role="Auto-Pipeline Orchestrator",
            action="Auto-Pipeline Executed",
            resource_type="RegulatoryDocument" if regulatory_document_id else "Document",
            resource_id=regulatory_document_id or document_id,
            resource_name=resource_name,
            details=summary_msg,
        )

        if obligations_extracted > 0 or mappings_created > 0 or gaps_detected > 0:
            NotificationRepository(self.db).create(
                {
                    "organization_id": organization_id,
                    "user_id": user_id,
                    "title": f"Auto-Pipeline Complete: {resource_name[:120]}",
                    "message": summary_msg,
                    "notification_type": "warning" if gaps_detected > 0 else "info",
                }
            )

        return {
            "status": "partial_rate_limited" if rate_limited else "success",
            "partial": rate_limited,
            "resource_name": resource_name,
            "triage_scope": org.regulated_scope,
            "obligations_extracted": obligations_extracted,
            "total_document_obligations": len(doc_obligations),
            "mappings_created": mappings_created,
            "gaps_detected": gaps_detected,
            "warnings": warnings,
            "message": summary_msg,
        }
