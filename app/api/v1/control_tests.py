
from datetime import datetime, date, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.control_repository import ControlRepository
from app.repositories.control_test_repository import ControlTestRepository


router = APIRouter(
    prefix="/control-tests",
    tags=["Control Testing"]
)


class ControlTestCreate(BaseModel):

    organization_id: int
    control_id: int
    test_name: str = Field(min_length=3, max_length=255)
    test_description: str = Field(min_length=5)
    next_test_date: date | None = None


class ControlTestResult(BaseModel):

    test_result: str
    findings: str | None = None
    next_test_date: date | None = None


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/")
def create_test(
    data: ControlTestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, data.organization_id, current_user.id)

    control = ControlRepository(db).get_by_id(
        data.control_id,
        data.organization_id
    )

    if not control:
        raise HTTPException(404, "Control not found")

    if control.status != "active":
        raise HTTPException(400, "Control is not active")

    test = ControlTestRepository(db).create({
        **data.model_dump(),
        "tested_by": current_user.id,
        "test_result": "pending",
        "review_status": "pending"
    })

    return {
        "message": "Control test created",
        "test_id": test.id,
        "test_result": test.test_result
    }


@router.get("/")
def list_tests(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    tests = ControlTestRepository(db).get_all(
        organization_id
    )

    return {
        "total": len(tests),
        "tests": [
            {
                "id": t.id,
                "control_id": t.control_id,
                "test_name": t.test_name,
                "test_result": t.test_result,
                "review_status": t.review_status,
                "tested_at": t.tested_at,
                "next_test_date": t.next_test_date
            }
            for t in tests
        ]
    }


@router.patch("/{test_id}/result")
def update_test_result(
    test_id: int,
    organization_id: int,
    data: ControlTestResult,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    if data.test_result not in ("pass", "fail", "inconclusive"):
        raise HTTPException(400, "Invalid test result")

    repository = ControlTestRepository(db)

    test = repository.get_by_id(test_id, organization_id)

    if not test:
        raise HTTPException(404, "Control test not found")

    if test.test_result != "pending":
        raise HTTPException(409, "Test result has already been submitted")

    if data.next_test_date and data.next_test_date < date.today():
        raise HTTPException(400, "Next test date cannot be in the past")

    test = repository.update(
        test,
        {
            "test_result": data.test_result,
            "findings": data.findings,
            "next_test_date": data.next_test_date,
            "tested_at": datetime.now(timezone.utc)
        }
    )

    return {
        "message": "Test result submitted",
        "test_id": test.id,
        "test_result": test.test_result,
        "review_status": test.review_status
    }
