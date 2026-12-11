from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


class AuditLogRepository:

    def __init__(self, db: Session):
        self.db = db

    def record(
        self,
        *,
        organization_id: int,
        action: str,
        resource_type: str,
        resource_name: str,
        actor_name: str = "System",
        actor_role: str = "Automated Pipeline",
        user_id: int | None = None,
        resource_id: int | None = None,
        details: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            actor_name=actor_name[:150],
            actor_role=actor_role[:100],
            action=action[:150],
            resource_type=resource_type[:80],
            resource_id=resource_id,
            resource_name=resource_name[:300],
            details=details,
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def get_by_organization(self, organization_id: int, limit: int = 200) -> list[AuditLog]:
        statement = (
            select(AuditLog)
            .where(AuditLog.organization_id == organization_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
        return list(self.db.scalars(statement).all())
