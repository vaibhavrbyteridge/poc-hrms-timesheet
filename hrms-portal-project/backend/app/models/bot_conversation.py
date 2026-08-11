"""BotConversation SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class BotConversation(Base):
    """Model for tracking bot conversations between users and the AI assistant."""

    __tablename__ = "bot_conversations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(String(100), unique=True, nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_activity_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(
        Enum("active", "archived", "closed", name="bot_conv_status"),
        default="active",
    )

    # Relationships
    user = relationship("User", backref="bot_conversations")
    messages = relationship("BotMessage", back_populates="conversation")
    sessions = relationship("BotSession", back_populates="conversation")
