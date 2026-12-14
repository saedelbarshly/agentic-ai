"""Notification worker: takes messages from RabbitMQ and sends them.

Run it from notification-sys/ (a separate process from the API):

    python -m app.workers.notification_worker

For each message:
    1. parse the JSON into NotificationMessage
    2. load the notification row by id (the DB is the source of truth)
    3. skip it if it is already "sent" (RabbitMQ can deliver a message twice)
    4. pick the sender for its channel and send
    5. set status "sent" or "failed"
    6. ack, so RabbitMQ deletes the message
"""

import logging
import time

from pika.adapters.blocking_connection import BlockingChannel
from pika.spec import Basic, BasicProperties
from pydantic import ValidationError

from app.core.config import settings
from app.core.enums import NotificationStatus
from app.core.logging import setup_logging
from app.db.session import SessionLocal
from app.messaging.connection import create_connection, declare_queue
from app.messaging.messages import NotificationMessage
from app.repositories.notification_repository import NotificationRepository
from app.senders import SendError, UnsupportedChannelError, get_sender

logger = logging.getLogger(__name__)


def process_message(message: NotificationMessage) -> None:
    """Business part of the worker: no pika here, so it is easy to test on its own."""
    with SessionLocal() as db:  # one DB session per message, closed at the end
        repository = NotificationRepository(db)
        notification = repository.get_by_id(message.notification_id)

        if notification is None:
            logger.warning("Notification %s not found in DB; dropping message", message.notification_id)
            return

        if notification.status == NotificationStatus.SENT.value:
            logger.info("Notification %s already sent; skipping duplicate", notification.id)
            return

        try:
            get_sender(notification.channel).send(notification)
        except (SendError, UnsupportedChannelError):
            logger.exception("Sending notification %s failed", notification.id)
            repository.update_status(notification.id, NotificationStatus.FAILED)
            return

        repository.update_status(notification.id, NotificationStatus.SENT)
        logger.info("Notification %s sent", notification.id)


def on_message(
    channel: BlockingChannel,
    method: Basic.Deliver,
    properties: BasicProperties,
    body: bytes,
) -> None:
    """pika calls this for every message. Decides between ack / reject / nack."""
    try:
        message = NotificationMessage.model_validate_json(body)
    except ValidationError:
        # Bad message: retrying will never fix it, so drop it (later: send to a dead-letter queue).
        logger.exception("Invalid message, rejecting: %r", body)
        channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
        return

    try:
        process_message(message)
    except Exception:
        # Unexpected error (e.g. DB down). Put the message back so it is retried.
        # The short pause avoids a tight retry loop. Later: retry count + dead-letter queue.
        logger.exception("Error processing notification %s; requeueing", message.notification_id)
        time.sleep(1)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return

    # Only now tell RabbitMQ it can delete the message.
    channel.basic_ack(delivery_tag=method.delivery_tag)


def main() -> None:
    setup_logging()

    connection = create_connection()
    channel = connection.channel()
    declare_queue(channel)

    # Take one message at a time: the next one comes only after we ack this one.
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(
        queue=settings.RABBITMQ_QUEUE,
        on_message_callback=on_message,
        auto_ack=False,  # we ack manually, after the work is done
    )

    logger.info("Worker waiting for messages on queue %r. Press CTRL+C to stop.", settings.RABBITMQ_QUEUE)
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        logger.info("Stopping worker...")
        channel.stop_consuming()
    finally:
        connection.close()


if __name__ == "__main__":
    main()
