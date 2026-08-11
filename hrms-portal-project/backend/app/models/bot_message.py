"""BotMessage SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class BotMessage(Base):
    """Model for storing messages exchanged in bot conversations."""

    __tablename__ = "bot_messages"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(
        String(100),
        ForeignKey("bot_conversations.conversation_id"),
        nullable=False,
        index=True,
    )
    sender_type = Column(
        Enum("user", "bot", name="bot_sender_type"),
        nullable=False,
    )
    content = Column(Text, nullable=False)
    message_format = Column(
        Enum("text", "adaptive_card", "suggestion", name="bot_msg_format"),
        default="text",
    )
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    conversation = relationship("BotConversation", back_populates="messages")
