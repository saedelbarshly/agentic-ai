import uuid

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.enums import NotificationStatus
from app.models.notification import Notification


class NotificationRepository:
    """Only database access. No Pydantic, no HTTP."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, notification: Notification) -> Notification:
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)  # load server defaults (created_at, updated_at)
        return notification

    def get_by_id(self, notification_id: uuid.UUID) -> Notification | None:
        return self.db.get(Notification, notification_id)

    def update_status(
        self,
        notification_id: uuid.UUID,
        new_status: NotificationStatus,
        *,
        expected_status: NotificationStatus | None = None,
    ) -> bool:
        """Set the status in one UPDATE statement. Returns True if a row changed.

        expected_status makes it conditional:
            UPDATE notifications SET status = :new
            WHERE id = :id AND status = :expected
        so we never overwrite a status that someone else (the worker) already moved on.
        """
        stmt = (
            update(Notification)
            .where(Notification.id == notification_id)
            .values(status=new_status.value)
        )
        if expected_status is not None:
            stmt = stmt.where(Notification.status == expected_status.value)

        result = self.db.execute(stmt)
        self.db.commit()
        return result.rowcount == 1

    def refresh(self, notification: Notification) -> Notification:
        """Reload the object from the DB (after an UPDATE that bypassed it)."""
        self.db.refresh(notification)
        return notification
