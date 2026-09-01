"""OutlookEmail SQLAlchemy model for the outlook_emails table.

Stores a lightweight snapshot of the user's synced Outlook messages so the AI
can answer email questions from MySQL instead of hitting Microsoft Graph on
every chat turn. Emails are NOT tasks and are intentionally kept out of
todo_tasks.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Text, UniqueConstraint, Index
from sqlalchemy.types import JSON

from app.database.base import Base, GUID


class OutlookEmail(Base):
    """A synced Outlook email for the current user."""

    __tablename__ = "outlook_emails"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)

    external_id = Column(String(255), nullable=False)  # Graph message id
    sender_email = Column(String(254))
    sender_name = Column(String(255))
    subject = Column(String(500))
    body = Column(Text)
    received_at = Column(DateTime)
    is_read = Column(Boolean, default=False)
    importance = Column(String(30))  # low | normal | high
    has_attachments = Column(Boolean, default=False)
    raw_data = Column(JSON)

    fetched_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "external_id", name="uq_outlook_user_external"),
        Index("ix_outlook_user_received", "user_id", "received_at"),
    )

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "external_id": self.external_id,
            "sender_email": self.sender_email,
            "sender_name": self.sender_name,
            "subject": self.subject,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "is_read": self.is_read,
            "importance": self.importance,
            "has_attachments": self.has_attachments,
        }
