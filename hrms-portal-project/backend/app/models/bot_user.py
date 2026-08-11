"""BotUser SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class BotUser(Base):
    """Model for mapping Teams Replica users to HRMS users."""

    __tablename__ = "bot_users"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    teams_user_id = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(254), nullable=False, index=True)
    display_name = Column(String(100), nullable=False)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=True)
    last_active_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", backref="bot_users")
