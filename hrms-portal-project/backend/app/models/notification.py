"""Notification SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Enum, ForeignKey, Integer, Text

from app.database.base import Base, GUID


class Notification(Base):
    """Notification model for proactive reminders and suggestions."""

    __tablename__ = "notifications"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        GUID(), ForeignKey("users.id"), nullable=False, index=True
    )
    type = Column(
        Enum("reminder", "suggestion", name="notification_type"),
        nullable=False,
    )
    content = Column(Text, nullable=False)
    status = Column(
        Enum("pending", "delivered", "failed", "discarded", name="notification_status"),
        default="pending",
    )
    retry_count = Column(Integer, default=0)
    notification_date = Column(Date, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)
