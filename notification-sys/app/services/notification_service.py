import logging

from sqlalchemy.orm import Session

from app.core.enums import NotificationStatus
from app.messaging import NotificationMessage, NotificationPublisher, PublishError
from app.models.notification import Notification
from app.repositories.notification_repository import NotificationRepository
from app.schemas.notification import NotificationCreate

logger = logging.getLogger(__name__)


class NotificationService:
    """Business rules. No HTTP, no SQL, no pika."""

    def __init__(self, db: Session, publisher: NotificationPublisher | None = None) -> None:
        self.repository = NotificationRepository(db)
        # The publisher can be passed in (e.g. a fake one in tests); otherwise use the real one.
        self.publisher = publisher or NotificationPublisher()

    def create_notification(self, payload: NotificationCreate) -> Notification:
        # 1) Save first: the DB is the source of truth.
        notification = Notification(
            recipient=payload.recipient,
            channel=payload.channel.value,
            title=payload.title,
            body=payload.body,
            status=NotificationStatus.PENDING.value,  # every new notification starts as pending
        )
        notification = self.repository.create(notification)

        # 2) Hand it to RabbitMQ. A failure here does NOT fail the request:
        #    the notification is saved, so the client still gets 201 (status "pending").
        self._enqueue(notification)
        return notification

    def _enqueue(self, notification: Notification) -> None:
        message = NotificationMessage(
            notification_id=notification.id,
            channel=notification.channel,
        )

        try:
            self.publisher.publish(message)
        except PublishError:
            logger.exception(
                "Notification %s saved but not queued; it stays pending", notification.id
            )
            return

        # 3) Mark it queued, but only if it is still pending. The worker might have
        #    picked the message up and already set "sent"; we must not overwrite that.
        self.repository.update_status(
            notification.id,
            NotificationStatus.QUEUED,
            expected_status=NotificationStatus.PENDING,
        )
        self.repository.refresh(notification)  # return the real, current status
