
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.services.vector_search_service import VectorSearchService


router = APIRouter(
    prefix="/search",
    tags=["AI Semantic Search"],
)


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    organization_id: int
    limit: int = Field(default=5, ge=1, le=20)


@router.post("/semantic")
def semantic_search(
    data: SearchRequest,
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
        results = VectorSearchService(db).search(
            query=data.query,
            organization_id=data.organization_id,
            limit=data.limit,
        )

        return {
            "query": data.query,
            "total_results": len(results),
            "results": results,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))
