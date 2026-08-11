"""BotNotification SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, Text
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class BotNotification(Base):
    """Model for tracking proactive notifications sent to users via the bot."""

    __tablename__ = "bot_notifications"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)
    notification_type = Column(
        Enum("reminder", "alert", "follow_up", name="bot_notif_type"),
        nullable=False,
    )
    content = Column(Text, nullable=False)
    status = Column(
        Enum("pending", "delivered", "failed", name="bot_notif_status"),
        default="pending",
    )
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", backref="bot_notifications")
