import logging

from app.core.enums import NotificationChannel
from app.models.notification import Notification
from app.senders.base import Sender

logger = logging.getLogger(__name__)


class EmailSender(Sender):
    """Email sender. For now it only logs; a real provider (SMTP, SES, SendGrid...) comes later."""

    channel = NotificationChannel.EMAIL

    def send(self, notification: Notification) -> None:
        logger.info(
            "[EMAIL] to=%s subject=%r body=%r (id=%s)",
            notification.recipient,
            notification.title,
            notification.body,
            notification.id,
        )
