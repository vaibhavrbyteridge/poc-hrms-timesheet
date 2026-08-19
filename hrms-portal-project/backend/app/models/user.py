"""User SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class User(Base):
    """User model representing employees who log time against tasks."""

    __tablename__ = "users"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    email = Column(String(254), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    employee_id = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    role = Column(
        Enum("user", "manager", "admin", name="user_role"),
        default="user",
        nullable=False,
    )
    manager_name = Column(String(100), nullable=True)
    manager_email = Column(String(254), nullable=True)
    timezone = Column(String(50), default="UTC", nullable=False)
    jira_account_id = Column(String(128), nullable=True)
    ms_graph_token_encrypted = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    timesheet_entries = relationship("TimesheetEntry", back_populates="user")
    messages = relationship("ConversationMessage", back_populates="user")
