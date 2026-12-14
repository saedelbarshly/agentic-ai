import logging

from app.core.enums import NotificationChannel
from app.models.notification import Notification
from app.senders.base import Sender

logger = logging.getLogger(__name__)


class PushSender(Sender):
    """Push sender. For now it only logs; a real service (FCM, APNs...) comes later."""

    channel = NotificationChannel.PUSH

    def send(self, notification: Notification) -> None:
        logger.info(
            "[PUSH] device=%s title=%r body=%r (id=%s)",
            notification.recipient,
            notification.title,
            notification.body,
            notification.id,
        )
