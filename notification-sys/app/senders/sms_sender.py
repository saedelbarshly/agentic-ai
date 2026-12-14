import logging

from app.core.enums import NotificationChannel
from app.models.notification import Notification
from app.senders.base import Sender

logger = logging.getLogger(__name__)


class SmsSender(Sender):
    """SMS sender. For now it only logs; a real gateway (Twilio, Vonage...) comes later."""

    channel = NotificationChannel.SMS

    def send(self, notification: Notification) -> None:
        logger.info(
            "[SMS] to=%s text=%r (id=%s)",
            notification.recipient,
            f"{notification.title}: {notification.body}",
            notification.id,
        )
