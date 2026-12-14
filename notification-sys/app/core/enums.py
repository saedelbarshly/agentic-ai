"""Enums shared by every layer: models, schemas, messaging and (later) the worker.

They live here, not in schemas or models, so no layer has to import another
layer just to get a list of allowed values.
"""

from enum import Enum


class NotificationChannel(str, Enum):
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"


class NotificationStatus(str, Enum):
    """Lifecycle of a notification.

    pending ──(published OK)──► queued ──(worker sent)──► sent
       │                                  └──(error)────► failed
       └── stays pending if publishing to RabbitMQ failed
    """

    PENDING = "pending"   # saved in the DB, not in the queue yet
    QUEUED = "queued"     # published to RabbitMQ, waiting for the worker
    SENT = "sent"         # the worker delivered it
    FAILED = "failed"     # the worker tried and failed
