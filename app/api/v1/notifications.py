
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.notification_repository import NotificationRepository


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"]
)


def verify_org(db, organization_id, user_id):
    organization = OrganizationRepository(db).get_for_user(
        organization_id, user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.get("/")
def list_notifications(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_org(db, organization_id, current_user.id)

    items = NotificationRepository(db).get_all(
        organization_id, current_user.id
    )

    return {
        "total": len(items),
        "notifications": [
            {
                "id": item.id,
                "title": item.title,
                "message": item.message,
                "notification_type": item.notification_type,
                "is_read": item.is_read,
                "email_sent": item.email_sent,
                "created_at": item.created_at
            }
            for item in items
        ]
    }


@router.get("/unread-count")
def unread_count(
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_org(db, organization_id, current_user.id)

    items = NotificationRepository(db).get_all(
        organization_id, current_user.id
    )

    return {
        "unread_count": sum(not item.is_read for item in items)
    }


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_org(db, organization_id, current_user.id)

    repository = NotificationRepository(db)

    items = repository.get_all(
        organization_id, current_user.id
    )

    notification = next(
        (item for item in items if item.id == notification_id),
        None
    )

    if not notification:
        raise HTTPException(404, "Notification not found")

    repository.mark_read(notification)

    return {
        "message": "Notification marked as read",
        "notification_id": notification.id,
        "is_read": True
    }
