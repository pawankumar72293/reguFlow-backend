
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.services.rag_service import RAGService

router = APIRouter(
    prefix="/ai",
    tags=["ReguFlow AI Intelligence"],
)

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    organization_id: int
    limit: int = Field(default=5, ge=1, le=10)

@router.post("/ask")
def ask_regulatory_question(
    data: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    organization = OrganizationRepository(db).get_for_user(
        data.organization_id,
        current_user.id,
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    try:
        return RAGService(db).ask(
            question=data.question,
            organization_id=data.organization_id,
            limit=data.limit,
        )

    except ValueError as error:
        raise HTTPException(400, str(error))

    except Exception:
        raise HTTPException(
            502,
            "AI service is temporarily unavailable"
        )