import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class NotificationChannel(str, Enum):
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"


class NotificationCreate(BaseModel):
    """What the client sends. No id / status / created_at: the server sets those."""

    recipient: str = Field(min_length=1, max_length=255)
    channel: NotificationChannel
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)


class NotificationRead(BaseModel):
    """What the API returns. Built straight from the ORM object."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient: str
    channel: NotificationChannel
    title: str
    body: str
    status: str
    created_at: datetime
