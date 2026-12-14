from app.core.enums import NotificationChannel
from app.senders.base import Sender, UnsupportedChannelError
from app.senders.email_sender import EmailSender
from app.senders.push_sender import PushSender
from app.senders.sms_sender import SmsSender

# channel -> sender. Every NotificationChannel needs an entry here.
_SENDERS: dict[NotificationChannel, Sender] = {
    NotificationChannel.EMAIL: EmailSender(),
    NotificationChannel.SMS: SmsSender(),
    NotificationChannel.PUSH: PushSender(),
}


def get_sender(channel: NotificationChannel | str) -> Sender:
    """Return the sender for a channel, or raise UnsupportedChannelError."""
    try:
        return _SENDERS[NotificationChannel(channel)]
    except (KeyError, ValueError):
        raise UnsupportedChannelError(f"No sender registered for channel {channel!r}") from None
