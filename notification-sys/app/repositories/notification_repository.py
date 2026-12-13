import uuid

from sqlalchemy.orm import Session

from app.models.notification import Notification


class NotificationRepository:
    """Only database access. No Pydantic, no HTTP."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, notification: Notification) -> Notification:
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)  # load server defaults (created_at, updated_at)
        return notification

    def get_by_id(self, notification_id: uuid.UUID) -> Notification | None:
        return self.db.get(Notification, notification_id)
