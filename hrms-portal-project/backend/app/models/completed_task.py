"""CompletedTask SQLAlchemy model for the completed_tasks table.

Tracks work done against todo_tasks. Each row represents a work session
(hours spent on a specific task on a specific day). Only completed_tasks
entries get logged to the timesheet.

Flow: todo_tasks → user completes work → completed_tasks → log → timesheet_entries
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Index, String, Text

from app.database.base import Base, GUID


class CompletedTask(Base):
    """Completed work entry — tracks hours worked against a todo_task."""

    __tablename__ = "completed_tasks"

    __table_args__ = (
        Index("ix_completed_user_workdate", "user_id", "work_date"),
    )

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)
    todo_task_id = Column(GUID(), ForeignKey("todo_tasks.id"), nullable=False, index=True)

    # What was done (copied from todo_task for easy display)
    title = Column(String(500), nullable=False)
    description = Column(Text)
    jira_ref = Column(String(20))
    category = Column(String(30))  # 'meeting', 'development', 'code_review', 'manual_activity'

    # Time tracking
    hours_worked = Column(Float, nullable=False)  # Hours spent THIS session
    work_date = Column(Date, nullable=False, default=date.today)  # Date work was done

    # Status
    logged_to_timesheet = Column(Boolean, default=False)  # Has been persisted to timesheet_entries?

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        """Convert to dict for LLM context."""
        return {
            "id": str(self.id),
            "todo_task_id": str(self.todo_task_id),
            "title": self.title,
            "jira_ref": self.jira_ref,
            "category": self.category,
            "hours_worked": self.hours_worked,
            "work_date": self.work_date.isoformat() if self.work_date else None,
            "logged_to_timesheet": self.logged_to_timesheet,
        }
