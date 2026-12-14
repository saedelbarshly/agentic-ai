import pika
from pika.adapters.blocking_connection import BlockingChannel

from app.core.config import settings


def get_connection_parameters() -> pika.URLParameters:
    """Build connection settings from RABBITMQ_URL (amqp://user:pass@host:5672/)."""
    params = pika.URLParameters(settings.RABBITMQ_URL)
    # If RabbitMQ blocks publishers (e.g. low memory/disk), fail after 5s instead of hanging forever.
    params.blocked_connection_timeout = 5
    return params


def create_connection() -> pika.BlockingConnection:
    """Open a new TCP connection to RabbitMQ.

    BlockingConnection is NOT thread-safe: never share one connection
    between threads (FastAPI runs sync endpoints in a thread pool).
    """
    return pika.BlockingConnection(get_connection_parameters())


def declare_queue(channel: BlockingChannel, queue_name: str = settings.RABBITMQ_QUEUE) -> None:
    """Create the queue if it doesn't exist yet. Safe to call many times (idempotent).

    durable=True: the queue itself survives a RabbitMQ restart.
    Both the publisher and the worker call this, so whichever starts first creates it.
    """
    channel.queue_declare(queue=queue_name, durable=True)
