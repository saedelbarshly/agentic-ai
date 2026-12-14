import uuid

from pydantic import BaseModel

from app.core.enums import NotificationChannel


class NotificationMessage(BaseModel):
    """The contract between the API (publisher) and the worker (consumer).

    Only the id travels in the message: the database is the source of truth,
    so the worker loads the full, current row by id.
    `channel` is included so the worker (or later, routing) can pick a sender
    without a DB lookup.
    """

    notification_id: uuid.UUID
    channel: NotificationChannel
