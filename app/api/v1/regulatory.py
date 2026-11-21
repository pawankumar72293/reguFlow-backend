
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.schemas.regulatory import (
    RegulatorCreate,
    RegulatorResponse,
    SourceCreate,
    SourceResponse,
    RegulatoryUpdateCreate,
    RegulatoryUpdateResponse,
)

from app.services.regulatory_service import RegulatoryService

router = APIRouter(
    prefix="/regulatory",
    tags=["Regulatory Management"],
    dependencies=[Depends(get_current_user)],
)

@router.post(
    "/regulators",
    response_model=RegulatorResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_regulator(
    data: RegulatorCreate,
    db: Session = Depends(get_db),
):
    service = RegulatoryService(db)

    try:
        return service.create_regulator(data)
    except ValueError as error:
        raise HTTPException(400, str(error))

@router.get(
    "/regulators",
    response_model=list[RegulatorResponse],
)
def get_regulators(db: Session = Depends(get_db)):
    return RegulatoryService(db).list_regulators()

@router.post(
    "/sources",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_source(
    data: SourceCreate,
    db: Session = Depends(get_db),
):
    try:
        return RegulatoryService(db).create_source(data)
    except ValueError as error:
        raise HTTPException(404, str(error))

@router.get(
    "/regulators/{regulator_id}/sources",
    response_model=list[SourceResponse],
)
def get_sources(
    regulator_id: int,
    db: Session = Depends(get_db),
):
    try:
        return RegulatoryService(db).list_sources(regulator_id)
    except ValueError as error:
        raise HTTPException(404, str(error))

@router.post(
    "/updates",
    response_model=RegulatoryUpdateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_update(
    data: RegulatoryUpdateCreate,
    db: Session = Depends(get_db),
):
    try:
        return RegulatoryService(db).create_update(data)
    except ValueError as error:
        raise HTTPException(400, str(error))

@router.get(
    "/updates",
    response_model=list[RegulatoryUpdateResponse],
)
def get_updates(
    regulator_id: int | None = None,
    db: Session = Depends(get_db),
):
    try:
        return RegulatoryService(db).list_updates(regulator_id)
    except ValueError as error:
        raise HTTPException(404, str(error))

@router.get(
    "/updates/{update_id}",
    response_model=RegulatoryUpdateResponse,
)
def get_update(
    update_id: int,
    db: Session = Depends(get_db),
):
    try:
        return RegulatoryService(db).get_update(update_id)
    except ValueError as error:
        raise HTTPException(404, str(error))