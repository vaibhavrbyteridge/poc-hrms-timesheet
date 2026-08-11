"""LoginAttempt SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, String

from app.database.base import Base, GUID


class LoginAttempt(Base):
    """Login attempt model for tracking authentication attempts."""

    __tablename__ = "login_attempts"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    username = Column(String(254), nullable=False, index=True)
    success = Column(Boolean, nullable=False)
    attempted_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    ip_address = Column(String(45), nullable=False)
