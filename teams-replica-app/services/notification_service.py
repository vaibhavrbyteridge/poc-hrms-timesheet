"""Notification service - Business logic for notifications."""
import uuid
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import Notification


class NotificationService:
    """Handles notification business logic."""

    def __init__(self, db: Session):
        self.db = db

    def create_notification(
        self,
        user_id: str,
        title: str,
        body: Optional[str] = None,
        notification_type: str = "info",
        source: Optional[str] = None,
        reference_id: Optional[str] = None,
    ) -> Notification:
        """Create a new notification."""
        notification = Notification(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title,
            body=body,
            notification_type=notification_type,
            source=source,
            reference_id=reference_id,
        )
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)
        return notification

    def get_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        limit: int = 50,
    ) -> List[Notification]:
        """Get notifications for a user."""
        query = (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
        )

        if unread_only:
            query = query.filter(Notification.is_read == False)

        return query.limit(limit).all()

    def mark_as_read(self, notification_id: str, user_id: str) -> bool:
        """Mark a notification as read."""
        notification = self.db.query(Notification).filter(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        ).first()

        if not notification:
            return False

        notification.is_read = True
        self.db.commit()
        return True

    def mark_all_as_read(self, user_id: str) -> int:
        """Mark all notifications as read for a user. Returns count updated."""
        count = (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read == False)
            .update({"is_read": True})
        )
        self.db.commit()
        return count

    def get_unread_count(self, user_id: str) -> int:
        """Get the count of unread notifications."""
        return (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read == False)
            .count()
        )

    def delete_notification(self, notification_id: str, user_id: str) -> bool:
        """Delete a notification."""
        notification = self.db.query(Notification).filter(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        ).first()

        if not notification:
            return False

        self.db.delete(notification)
        self.db.commit()
        return True
