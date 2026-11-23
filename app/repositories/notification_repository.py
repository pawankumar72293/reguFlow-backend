
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification import Notification


class NotificationRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data):
        notification = Notification(**data)
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)
        return notification

    def get_all(self, organization_id, user_id):
        statement = (
            select(Notification)
            .where(
                Notification.organization_id == organization_id,
                Notification.user_id == user_id
            )
            .order_by(Notification.created_at.desc())
        )
        return list(self.db.scalars(statement).all())

    def mark_read(self, notification):
        notification.is_read = True
        self.db.commit()
        self.db.refresh(notification)
        return notification
