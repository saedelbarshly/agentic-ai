import logging

import pika
from pika.exceptions import AMQPError

from app.core.config import settings
from app.messaging.connection import create_connection, declare_queue
from app.messaging.messages import NotificationMessage

logger = logging.getLogger(__name__)


class PublishError(Exception):
    """Raised when a message could not be handed to RabbitMQ.

    It hides pika's own exceptions, so callers (the service) don't need to
    import pika or know which broker we use.
    """


class NotificationPublisher:
    """Publishes notification messages to the RabbitMQ queue.

    Minimal version: opens a new connection for each publish. That is slower
    than reusing one connection, but it is thread-safe and simple. A shared,
    pooled connection is a later optimization.
    """

    def __init__(self, queue_name: str = settings.RABBITMQ_QUEUE) -> None:
        self.queue_name = queue_name

    def publish(self, message: NotificationMessage) -> None:
        """Send one message. Raises PublishError if it can't be delivered."""
        try:
            with create_connection() as connection:      # closes the connection at the end
                channel = connection.channel()
                declare_queue(channel, self.queue_name)

                # Publisher confirms: basic_publish now waits until RabbitMQ says
                # "I have it", and raises if it was rejected or unroutable.
                channel.confirm_delivery()

                channel.basic_publish(
                    exchange="",                    # default exchange: routes by queue name
                    routing_key=self.queue_name,    # = the queue name
                    body=message.model_dump_json().encode("utf-8"),
                    properties=pika.BasicProperties(
                        content_type="application/json",
                        delivery_mode=pika.spec.PERSISTENT_DELIVERY_MODE,  # 2 = saved to disk
                        message_id=str(message.notification_id),
                    ),
                    mandatory=True,                 # raise UnroutableError if no queue matches
                )
        except (AMQPError, OSError) as exc:          # OSError: socket-level failures
            raise PublishError(
                f"Could not publish notification {message.notification_id}: {exc!r}"
            ) from exc

        logger.info(
            "Published notification %s (%s) to queue %s",
            message.notification_id,
            message.channel.value,
            self.queue_name,
        )
