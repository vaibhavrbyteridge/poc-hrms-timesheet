"""AuditLog SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, JSON

from app.database.base import Base, GUID


class AuditLog(Base):
    """Audit log model for recording timesheet modifications."""

    __tablename__ = "audit_logs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    actor_id = Column(
        GUID(), ForeignKey("users.id"), nullable=False, index=True
    )
    action = Column(
        Enum("create", "update", "delete", name="audit_action"),
        nullable=False,
    )
    entry_id = Column(
        GUID(), ForeignKey("timesheet_entries.id"), nullable=True
    )
    previous_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
