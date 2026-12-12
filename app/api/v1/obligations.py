
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.regulatory_document import RegulatoryDocument
from app.models.regulatory_source import RegulatorySource
from app.models.policy import Policy
from app.models.policy_mapping import PolicyMapping
from app.models.gap import Gap
from app.models.corrective_action import CorrectiveAction

from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.regulatory_document_repository import (
    RegulatoryDocumentRepository,
)
from app.repositories.obligation_repository import ObligationRepository

from app.services.auto_pipeline_service import AutoPipelineService
from app.services.gemini_service import GeminiRateLimitError
from app.services.obligation_extraction_service import (
    ObligationExtractionService,
)


router = APIRouter(
    prefix="/obligations",
    tags=["AI Obligation Management"],
)


class ObligationReviewRequest(BaseModel):
    review_status: str
    review_comment: str | None = None


class AutoPipelineRequest(BaseModel):
    organization_id: int
    document_id: int | None = None
    regulatory_document_id: int | None = None


def _verify_org(db: Session, organization_id: int, user_id: int):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id,
    )
    if not organization:
        raise HTTPException(404, "Organization not found")
    return organization


@router.post("/extract/{document_id}")
def extract_obligations(
    document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _verify_org(db, organization_id, current_user.id)

    document = DocumentRepository(db).get(
        document_id,
        organization_id,
    )

    if not document:
        raise HTTPException(404, "Document not found")

    try:
        result = ObligationExtractionService(db).extract(
            document_id,
            organization_id,
        )
        AuditLogRepository(db).record(
            organization_id=organization_id,
            user_id=current_user.id,
            actor_name=current_user.full_name or current_user.email,
            actor_role="Compliance Analyst",
            action="Obligations Extracted",
            resource_type="Document",
            resource_id=document.id,
            resource_name=document.original_filename,
            details=result.get("message")
            or f"Extracted {result.get('total_obligations', 0)} obligation(s).",
        )
        return result

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

    except ValueError as error:
        raise HTTPException(400, str(error))


@router.post("/extract-regulatory/{regulatory_document_id}")
def extract_regulatory_obligations(
    regulatory_document_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _verify_org(db, organization_id, current_user.id)

    reg_doc = RegulatoryDocumentRepository(db).get_by_id(
        regulatory_document_id,
        organization_id,
    )
    if not reg_doc:
        raise HTTPException(404, "Regulatory document not found")

    try:
        result = ObligationExtractionService(db).extract_from_regulatory_document(
            regulatory_document_id,
            organization_id,
        )
        AuditLogRepository(db).record(
            organization_id=organization_id,
            user_id=current_user.id,
            actor_name=current_user.full_name or current_user.email,
            actor_role="Compliance Analyst",
            action="Obligations Extracted (Gov Feed)",
            resource_type="RegulatoryDocument",
            resource_id=reg_doc.id,
            resource_name=reg_doc.title,
            details=result.get("message")
            or f"Extracted {result.get('total_obligations', 0)} obligation(s).",
        )
        return result

    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)

    except ValueError as error:
        raise HTTPException(400, str(error))


@router.post("/auto-pipeline")
def run_auto_pipeline(
    data: AutoPipelineRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _verify_org(db, data.organization_id, current_user.id)

    try:
        return AutoPipelineService(db).run(
            organization_id=data.organization_id,
            user_id=current_user.id,
            document_id=data.document_id,
            regulatory_document_id=data.regulatory_document_id,
        )
    except GeminiRateLimitError as error:
        headers = (
            {"Retry-After": str(error.retry_after_seconds)}
            if error.retry_after_seconds
            else None
        )
        raise HTTPException(429, str(error), headers=headers)
    except ValueError as error:
        raise HTTPException(400, str(error))


@router.get("/")
def get_obligations(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = _verify_org(db, organization_id, current_user.id)

    records = ObligationRepository(db).get_by_organization(organization_id)

    docs_by_id = {
        d.id: d
        for d in db.scalars(
            select(Document).where(Document.organization_id == organization_id)
        ).all()
    }
    reg_docs_by_id = {
        rd.id: rd
        for rd in db.scalars(
            select(RegulatoryDocument).where(
                RegulatoryDocument.organization_id == organization_id
            )
        ).all()
    }
    sources_by_id = {
        s.id: s
        for s in db.scalars(
            select(RegulatorySource).where(
                RegulatorySource.organization_id == organization_id
            )
        ).all()
    }
    chunks_by_id = {
        c.id: c
        for c in db.scalars(
            select(DocumentChunk).where(
                DocumentChunk.organization_id == organization_id
            )
        ).all()
    }

    mappings = db.scalars(
        select(PolicyMapping).where(PolicyMapping.organization_id == organization_id)
    ).all()
    mappings_by_obl: dict[int, int] = {}
    for m in mappings:
        mappings_by_obl[m.obligation_id] = mappings_by_obl.get(m.obligation_id, 0) + 1

    gaps = db.scalars(
        select(Gap).where(Gap.organization_id == organization_id)
    ).all()
    gaps_by_obl: dict[int, list] = {}
    for g in gaps:
        gaps_by_obl.setdefault(g.obligation_id, []).append(g)

    actions = db.scalars(
        select(CorrectiveAction).where(
            CorrectiveAction.organization_id == organization_id
        )
    ).all()
    actions_by_gap: dict[int, int] = {}
    for a in actions:
        actions_by_gap[a.gap_id] = actions_by_gap.get(a.gap_id, 0) + 1

    enriched = []
    for item in records:
        doc = docs_by_id.get(item.document_id) if item.document_id else None
        reg_doc = (
            reg_docs_by_id.get(item.regulatory_document_id)
            if item.regulatory_document_id
            else None
        )
        src = sources_by_id.get(reg_doc.source_id) if reg_doc and reg_doc.source_id else None
        chunk = chunks_by_id.get(item.source_chunk_id) if item.source_chunk_id else None

        source_doc_name = (
            reg_doc.title
            if reg_doc
            else (doc.original_filename if doc else None)
        )
        regulator_code = item.regulator_code or (src.authority if src else "Uploaded PDF")
        jurisdiction = (
            item.jurisdiction
            or (src.jurisdiction if src else None)
            or organization.country
            or "Global"
        )
        source_ref_label = item.source_reference_label or (
            f"Section {chunk.chunk_index + 1}" if chunk else None
        )

        obl_gaps = gaps_by_obl.get(item.id, [])
        open_gaps_count = sum(
            1 for g in obl_gaps if g.status not in ("resolved", "accepted")
        )
        actions_count = sum(actions_by_gap.get(g.id, 0) for g in obl_gaps)
        mapped_count = mappings_by_obl.get(item.id, 0)

        enriched.append(
            {
                "id": item.id,
                "document_id": item.document_id,
                "regulatory_document_id": item.regulatory_document_id,
                "source_chunk_id": item.source_chunk_id,
                "source_document_name": source_doc_name,
                "regulator_code": regulator_code,
                "jurisdiction": jurisdiction,
                "source_reference_label": source_ref_label,
                "title": item.title,
                "description": item.description,
                "ai_explanation": item.ai_explanation,
                "exact_source_text": item.exact_source_text,
                "regulatory_reference": item.regulatory_reference,
                "responsible_department": item.responsible_department,
                "evidence_required": item.evidence_required,
                "deadline_text": item.deadline_text,
                "effective_date_text": item.effective_date_text,
                "confidence_score": item.confidence_score,
                "priority": item.priority,
                "status": item.status,
                "review_status": item.review_status,
                "review_comment": item.review_comment,
                "reviewed_at": item.reviewed_at,
                "created_at": item.created_at,
                "mapped_policies_count": mapped_count,
                "open_gaps_count": open_gaps_count,
                "corrective_actions_count": actions_count,
            }
        )

    return {
        "total": len(enriched),
        "obligations": enriched,
    }


@router.get("/{obligation_id}")
def get_obligation_detail(
    obligation_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _verify_org(db, organization_id, current_user.id)

    obligation = ObligationRepository(db).get_by_id(obligation_id, organization_id)
    if not obligation:
        raise HTTPException(404, "Obligation not found")

    mappings = db.scalars(
        select(PolicyMapping).where(
            PolicyMapping.organization_id == organization_id,
            PolicyMapping.obligation_id == obligation_id,
        )
    ).all()
    policies_by_id = {
        p.id: p
        for p in db.scalars(
            select(Policy).where(Policy.organization_id == organization_id)
        ).all()
    }

    gaps = db.scalars(
        select(Gap).where(
            Gap.organization_id == organization_id,
            Gap.obligation_id == obligation_id,
        )
    ).all()
    gap_ids = [g.id for g in gaps]
    actions = (
        db.scalars(
            select(CorrectiveAction).where(
                CorrectiveAction.organization_id == organization_id,
                CorrectiveAction.gap_id.in_(gap_ids),
            )
        ).all()
        if gap_ids
        else []
    )

    return {
        "id": obligation.id,
        "title": obligation.title,
        "description": obligation.description,
        "exact_source_text": obligation.exact_source_text,
        "ai_explanation": obligation.ai_explanation,
        "evidence_required": obligation.evidence_required,
        "effective_date_text": obligation.effective_date_text,
        "review_status": obligation.review_status,
        "review_comment": obligation.review_comment,
        "reviewed_at": obligation.reviewed_at,
        "policy_mappings": [
            {
                "id": m.id,
                "policy_id": m.policy_id,
                "policy_name": policies_by_id[m.policy_id].name
                if m.policy_id in policies_by_id
                else f"Policy #{m.policy_id}",
                "mapping_status": m.mapping_status,
                "review_status": m.review_status,
                "rationale": m.rationale,
                "suggested_amendment": m.suggested_amendment,
            }
            for m in mappings
        ],
        "gaps": [
            {
                "id": g.id,
                "title": g.title,
                "severity": g.severity,
                "status": g.status,
                "due_date": g.due_date,
            }
            for g in gaps
        ],
        "corrective_actions": [
            {
                "id": a.id,
                "gap_id": a.gap_id,
                "title": a.title,
                "priority": a.priority,
                "status": a.status,
                "due_date": a.due_date,
            }
            for a in actions
        ],
    }


@router.patch("/{obligation_id}/review")
def review_obligation(
    obligation_id: int,
    organization_id: int,
    data: ObligationReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _verify_org(db, organization_id, current_user.id)

    allowed_statuses = {"pending", "approved", "rejected", "needs_correction"}
    normalized = data.review_status.strip().lower()
    if normalized not in allowed_statuses:
        raise HTTPException(
            400,
            "Invalid review_status. Allowed: pending, approved, rejected, needs_correction",
        )

    repository = ObligationRepository(db)
    obligation = repository.get_by_id(obligation_id, organization_id)
    if not obligation:
        raise HTTPException(404, "Obligation not found")

    obligation.review_status = normalized
    obligation.review_comment = (
        data.review_comment.strip() if data.review_comment else None
    )
    obligation.reviewed_by_user_id = current_user.id
    obligation.reviewed_at = datetime.now(timezone.utc)
    if normalized == "approved":
        obligation.status = "reviewed"
    elif normalized in ("rejected", "needs_correction"):
        obligation.status = "needs_revision"
    else:
        obligation.status = "identified"

    db.commit()
    db.refresh(obligation)

    action_label = {
        "approved": "Obligation Approved",
        "rejected": "Obligation Rejected",
        "needs_correction": "Obligation Correction Requested",
        "pending": "Obligation Reset to Pending",
    }[normalized]

    AuditLogRepository(db).record(
        organization_id=organization_id,
        user_id=current_user.id,
        actor_name=current_user.full_name or current_user.email,
        actor_role="Compliance Officer",
        action=action_label,
        resource_type="Obligation",
        resource_id=obligation.id,
        resource_name=obligation.title,
        details=obligation.review_comment or f"Review status set to {normalized}.",
    )

    return {
        "message": f"Obligation marked as {normalized}",
        "obligation_id": obligation.id,
        "review_status": obligation.review_status,
        "status": obligation.status,
        "review_comment": obligation.review_comment,
        "reviewed_at": obligation.reviewed_at,
    }
