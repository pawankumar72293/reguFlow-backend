from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.organization_repository import OrganizationRepository

router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Trail"],
)


@router.get("/")
def list_audit_logs(
    organization_id: int,
    limit: int = 200,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        current_user.id,
    )
    if not organization:
        raise HTTPException(404, "Organization not found")

    entries = AuditLogRepository(db).get_by_organization(
        organization_id,
        limit=max(1, min(limit, 500)),
    )

    return {
        "total": len(entries),
        "events": [
            {
                "id": item.id,
                "organization_id": item.organization_id,
                "user_id": item.user_id,
                "actor_name": item.actor_name,
                "actor_role": item.actor_role,
                "action": item.action,
                "resource_type": item.resource_type,
                "resource_id": item.resource_id,
                "resource_name": item.resource_name,
                "details": item.details,
                "created_at": item.created_at,
            }
            for item in entries
        ],
    }
