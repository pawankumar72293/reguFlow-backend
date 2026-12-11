import csv
import io
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.approval import Approval
from app.models.control import Control
from app.models.corrective_action import CorrectiveAction
from app.models.document import Document
from app.models.gap import Gap
from app.models.obligation import Obligation
from app.models.policy import Policy
from app.models.policy_mapping import PolicyMapping
from app.models.regulatory_document import RegulatoryDocument
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository

router = APIRouter(
    prefix="/reports",
    tags=["Compliance Reports"],
)


def _compute_executive_summary(db: Session, organization) -> dict:
    org_id = organization.id

    obligations = db.scalars(
        select(Obligation).where(Obligation.organization_id == org_id)
    ).all()
    policies = db.scalars(
        select(Policy).where(Policy.organization_id == org_id)
    ).all()
    mappings = db.scalars(
        select(PolicyMapping).where(PolicyMapping.organization_id == org_id)
    ).all()
    controls = db.scalars(
        select(Control).where(Control.organization_id == org_id)
    ).all()
    gaps = db.scalars(
        select(Gap).where(Gap.organization_id == org_id)
    ).all()
    actions = db.scalars(
        select(CorrectiveAction).where(CorrectiveAction.organization_id == org_id)
    ).all()
    approvals = db.scalars(
        select(Approval).where(Approval.organization_id == org_id)
    ).all()
    docs_count = len(
        db.scalars(select(Document.id).where(Document.organization_id == org_id)).all()
    )
    reg_docs_count = len(
        db.scalars(
            select(RegulatoryDocument.id).where(
                RegulatoryDocument.organization_id == org_id
            )
        ).all()
    )

    mapped_obl_ids = {m.obligation_id for m in mappings}
    open_gaps = [g for g in gaps if g.status not in ("resolved", "accepted")]
    base_weight = len(controls) * 10 + len(policies) * 15
    if base_weight == 0:
        compliance_score = 0
    else:
        compliance_score = round(
            max(0.0, min(100.0, ((base_weight - len(open_gaps) * 12) / base_weight) * 100))
        )

    return {
        "organization_id": org_id,
        "organization_name": organization.name,
        "industry": organization.industry,
        "country": organization.country,
        "regulated_scope": organization.regulated_scope,
        "compliance_score": compliance_score,
        "documents": {
            "uploaded_pdfs": docs_count,
            "captured_gov_documents": reg_docs_count,
        },
        "obligations": {
            "total": len(obligations),
            "pending_review": sum(1 for o in obligations if o.review_status == "pending"),
            "approved": sum(1 for o in obligations if o.review_status == "approved"),
            "needs_correction": sum(
                1 for o in obligations if o.review_status in ("needs_correction", "rejected")
            ),
            "mapped": sum(1 for o in obligations if o.id in mapped_obl_ids),
        },
        "policies": {
            "total": len(policies),
            "mappings_total": len(mappings),
            "covered": sum(1 for m in mappings if m.mapping_status == "covered"),
            "partially_covered": sum(
                1 for m in mappings if m.mapping_status == "partially_covered"
            ),
            "not_covered": sum(1 for m in mappings if m.mapping_status == "not_covered"),
        },
        "controls_total": len(controls),
        "gaps": {
            "total": len(gaps),
            "open": len(open_gaps),
            "resolved": sum(1 for g in gaps if g.status in ("resolved", "accepted")),
            "critical": sum(1 for g in open_gaps if g.severity == "critical"),
            "high": sum(1 for g in open_gaps if g.severity == "high"),
            "medium": sum(1 for g in open_gaps if g.severity == "medium"),
            "low": sum(1 for g in open_gaps if g.severity == "low"),
        },
        "corrective_actions": {
            "total": len(actions),
            "completed": sum(1 for a in actions if a.status == "completed"),
            "open": sum(
                1 for a in actions if a.status not in ("completed", "cancelled")
            ),
        },
        "approvals": {
            "total": len(approvals),
            "pending": sum(1 for a in approvals if a.status == "pending"),
            "approved": sum(1 for a in approvals if a.status == "approved"),
            "rejected": sum(1 for a in approvals if a.status == "rejected"),
        },
    }


@router.get("/executive-summary")
def get_executive_summary(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id,
    )
    if not organization:
        raise HTTPException(404, "Organization not found")

    return _compute_executive_summary(db, organization)


@router.get("/export")
def export_compliance_report_csv(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id,
    )
    if not organization:
        raise HTTPException(404, "Organization not found")

    summary = _compute_executive_summary(db, organization)
    obligations = db.scalars(
        select(Obligation).where(Obligation.organization_id == organization_id)
    ).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ReguFlow Executive Compliance Report", organization.name])
    writer.writerow(["Industry", organization.industry or "N/A", "Jurisdiction", organization.country or "Global"])
    writer.writerow(["Regulated Scope / Licenses", organization.regulated_scope or "Not specified"])
    writer.writerow(["Overall Compliance Score", f"{summary['compliance_score']}%"])
    writer.writerow([])
    writer.writerow(["Obligation ID", "Title", "Priority", "Review Status", "Regulator", "Jurisdiction", "Reference", "Source Quote"])
    for o in obligations:
        writer.writerow([
            f"OBL-{o.id:03d}",
            o.title,
            o.priority,
            o.review_status,
            o.regulator_code or "",
            o.jurisdiction or "",
            o.regulatory_reference or o.source_reference_label or "",
            o.exact_source_text or "",
        ])

    buffer.seek(0)
    filename = f"reguflow_compliance_report_org_{organization_id}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
