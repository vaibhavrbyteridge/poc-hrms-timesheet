"""TimesheetEntry SQLAlchemy model."""

import uuid
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class TimesheetEntry(Base):
    """Timesheet entry model for recording daily work activities."""

    __tablename__ = "timesheet_entries"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        GUID(), ForeignKey("users.id"), nullable=False, index=True
    )
    entry_date = Column(Date, nullable=False, index=True)
    jira_ref = Column(String(16), nullable=False)
    description = Column(String(500), nullable=False)
    hours = Column(Numeric(4, 2), nullable=False)
    status = Column(
        Enum("draft", "submitted", "approved", name="entry_status"),
        default="draft",
    )
    source = Column(
        Enum("jira", "kpi_kra", "user_input", "teams_call", "calendar", name="entry_source"),
        nullable=False,
    )
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="timesheet_entries")
