from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import NotificationCreate


class NotificationService:
    """Business rules. No HTTP, no SQL."""

    def __init__(self, db: Session) -> None:
        self.repository = NotificationRepository(db)

    def create_notification(self, payload: NotificationCreate) -> Notification:
        notification = Notification(
            recipient=payload.recipient,
            channel=payload.channel.value,
            title=payload.title,
            body=payload.body,
            status="pending",  # every new notification starts as pending
        )
        # Later: dispatch to a sender / push onto a queue here.
        return self.repository.create(notification)
