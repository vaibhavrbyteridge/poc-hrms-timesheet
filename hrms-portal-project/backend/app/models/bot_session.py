"""BotSession SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class BotSession(Base):
    """Model for tracking user sessions within bot conversations."""

    __tablename__ = "bot_sessions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False)
    conversation_id = Column(
        String(100),
        ForeignKey("bot_conversations.conversation_id"),
        nullable=False,
    )
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)
    session_state = Column(Text, nullable=True)

    # Relationships
    user = relationship("User", backref="bot_sessions")
    conversation = relationship("BotConversation", back_populates="sessions")
