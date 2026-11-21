
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.gap_repository import GapRepository
from app.repositories.business_impact_repository import BusinessImpactRepository


router = APIRouter(
    prefix="/business-impacts",
    tags=["Business Impact Assessment"]
)


class ImpactCreate(BaseModel):

    organization_id: int
    gap_id: int

    financial_impact: int = Field(ge=1, le=5)
    operational_impact: int = Field(ge=1, le=5)
    regulatory_impact: int = Field(ge=1, le=5)
    customer_impact: int = Field(ge=1, le=5)

    likelihood: int = Field(ge=1, le=5)

    assessment_notes: str | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


def calculate_risk(data):

    impact = (
        data.financial_impact
        + data.operational_impact
        + data.regulatory_impact
        + data.customer_impact
    ) / 4

    return round(impact * data.likelihood, 2)


def classify_risk(score):

    if score >= 20:
        return "critical"

    if score >= 12:
        return "high"

    if score >= 6:
        return "medium"

    return "low"


@router.post("/")
def create_assessment(
    data: ImpactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    gap = GapRepository(db).get_by_id(
        data.gap_id,
        data.organization_id
    )

    if not gap:
        raise HTTPException(404, "Gap not found")

    score = calculate_risk(data)
    risk_level = classify_risk(score)

    assessment = BusinessImpactRepository(db).create({
        **data.model_dump(),
        "risk_score": score,
        "risk_level": risk_level,
        "assessed_by": current_user.id
    })

    return {
        "message": "Impact assessment created",
        "assessment_id": assessment.id,
        "risk_score": score,
        "risk_level": risk_level
    }


@router.get("/")
def list_assessments(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    records = BusinessImpactRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(records),
        "assessments": [
            {
                "id": item.id,
                "gap_id": item.gap_id,
                "risk_score": item.risk_score,
                "risk_level": item.risk_level,
                "created_at": item.created_at
            }
            for item in records
        ]
    }


@router.get("/{assessment_id}")
def get_assessment(
    assessment_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    assessment = BusinessImpactRepository(db).get_by_id(
        assessment_id, organization_id
    )

    if not assessment:
        raise HTTPException(404, "Assessment not found")

    return {
        "id": assessment.id,
        "gap_id": assessment.gap_id,
        "financial_impact": assessment.financial_impact,
        "operational_impact": assessment.operational_impact,
        "regulatory_impact": assessment.regulatory_impact,
        "customer_impact": assessment.customer_impact,
        "likelihood": assessment.likelihood,
        "risk_score": assessment.risk_score,
        "risk_level": assessment.risk_level,
        "assessment_notes": assessment.assessment_notes
    }
