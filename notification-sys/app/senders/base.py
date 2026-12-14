from abc import ABC, abstractmethod

from app.core.enums import NotificationChannel
from app.models.notification import Notification


class SendError(Exception):
    """A sender tried to deliver a notification and failed (provider down, bad address...)."""


class UnsupportedChannelError(Exception):
    """No sender is registered for this channel yet."""


class Sender(ABC):
    """The interface every channel sender implements.

    The worker only knows this interface. It never knows whether it is
    talking to an email provider, an SMS gateway or a push service.
    """

    channel: NotificationChannel

    @abstractmethod
    def send(self, notification: Notification) -> None:
        """Deliver one notification. Raise SendError if delivery failed."""
