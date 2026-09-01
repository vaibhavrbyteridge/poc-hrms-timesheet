"""ToDoTask SQLAlchemy model for the todo_tasks table.

This table is the agent's memory — it stores all tasks fetched from
external sources (Jira, Calendar, Teams) and manually added by users
in chat. The LLM reads this table on every chat turn to understand
what the user is working on.

Accumulates over time until tasks are explicitly completed or cancelled.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.types import JSON

from app.database.base import Base, GUID


class ToDoTask(Base):
    """ToDoTask model for tracking user activities across all sources."""

    __tablename__ = "todo_tasks"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)

    # Identity & deduplication
    source = Column(String(20), nullable=False)  # 'jira', 'calendar', 'teams_call', 'user_input', 'kpi_kra'
    external_id = Column(String(100))  # Jira ticket ID, calendar event ID, etc.

    # Task details
    title = Column(String(500), nullable=False)
    description = Column(Text)
    project_name = Column(String(100))
    jira_ref = Column(String(20))  # "SCRUM-42" (null for non-jira)

    # Time tracking
    estimated_hours = Column(Float)  # From story points or event duration
    actual_hours = Column(Float)  # Filled when user completes/logs
    start_time = Column(DateTime)  # Event start time or task start date
    end_time = Column(DateTime)  # Event end time or deadline

    # Lifecycle
    status = Column(String(20), nullable=False, default="active")  # 'active', 'completed', 'cancelled'
    task_type = Column(String(20), nullable=False, default="do_today")  # 'do_today', 'partial_today', 'upcoming'

    # Metadata
    story_points = Column(Float)
    category = Column(String(30))  # 'meeting', 'development', 'code_review', 'manual_activity'
    confidence = Column(String(10), default="high")  # 'high', 'medium', 'low'
    raw_data = Column(JSON)  # Original API response for reference

    # Timestamps
    fetched_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime)  # When marked as completed
    logged_to_timesheet = Column(Boolean, default=False)  # Prevents double-logging

    # Running total of hours worked (sum of completed_tasks entries)
    hours_worked_total = Column(Float, default=0.0)

    __table_args__ = (
        UniqueConstraint("user_id", "source", "external_id", name="uq_todo_user_source_ext"),
        Index("ix_todo_user_status", "user_id", "status"),
    )

    def to_dict(self) -> dict:
        """Convert to a dict suitable for passing to the LLM as context."""
        return {
            "id": str(self.id),
            "source": self.source,
            "external_id": self.external_id,
            "title": self.title,
            "description": self.description,
            "project_name": self.project_name,
            "jira_ref": self.jira_ref,
            "estimated_hours": self.estimated_hours,
            "actual_hours": self.actual_hours,
            "hours_worked_total": self.hours_worked_total or 0.0,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status,
            "task_type": self.task_type,
            "category": self.category,
            "logged_to_timesheet": self.logged_to_timesheet,
        }
