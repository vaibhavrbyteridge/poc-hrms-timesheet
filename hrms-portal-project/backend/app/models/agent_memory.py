"""AgentMemory SQLAlchemy model for the agent_memory table."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.types import JSON

from app.database.base import Base, GUID


class AgentMemory(Base):
    """Agent memory model for storing user preferences, patterns, and conversations.

    Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
    """

    __tablename__ = "agent_memory"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        GUID(), ForeignKey("users.id"), nullable=False, index=True
    )
    memory_type = Column(String(50), nullable=False)  # 'preference', 'pattern', 'conversation'
    key = Column(String(255), nullable=False)
    value = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "memory_type", "key", name="uq_agent_memory_user_type_key"),
    )
