"""DailyStateService — the single source of truth for a user's daily work state.

This service computes a deterministic, deduplicated view of one day for one user
so the LLM never has to infer state, hours, or dedup from raw records.

Canonical rules (do NOT count the same work twice):
- ACTUAL work performed today  = completed_tasks rows for (user, work_date=today).
  This is the ONLY source for "worked hours" / utilisation. todo_tasks.actual_hours
  and hours_worked_total are aggregates for display, NOT independent hour sources.
  timesheet_entries are the official log, also NOT an independent hour source.
- A todo_task is PENDING today if it is 'active' AND has no completed_tasks row for
  today that marks it done. A task with recorded work today can still be pending
  (worked but not finished) — but it is shown under "completed work today", not
  under "pending", to avoid listing it in both places.
- MEETINGS have one stable identity (todo_tasks row, source calendar/teams_call).
  Attendance updates that same row + adds exactly one completed_tasks row keyed to
  it. Meetings never appear twice.

The daily target is 8h (POC).
"""

import logging
from datetime import date
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.completed_task import CompletedTask
from app.models.todo_task import ToDoTask

logger = logging.getLogger("app.services.daily_state")

TARGET_HOURS = 8.0
_MEETING_CATEGORIES = {"meeting"}
_MEETING_SOURCES = {"calendar", "teams_call"}


class DailyStateService:
    """Computes the canonical daily work state for a user."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_summary(self, user_id: UUID, target: date) -> dict:
        """Return the canonical daily summary dict (see module docstring)."""
        # 1. All of today's actual work sessions (the ONE source for hours).
        completed_today = await self._completed_today(user_id, target)

        # Which todo_tasks have work / completion recorded today.
        worked_task_ids = {c.todo_task_id for c in completed_today if c.todo_task_id}

        # 2. All active todo_tasks for the user (tasks accumulate across days).
        active_tasks = await self._active_tasks(user_id)

        # Split active tasks into meetings vs work, and pending vs worked-today.
        pending_work = []
        pending_meetings = []
        for t in active_tasks:
            is_meeting = (t.category or "").lower() in _MEETING_CATEGORIES or (
                t.source or ""
            ) in _MEETING_SOURCES
            worked_today = t.id in worked_task_ids
            bucket = {
                "id": str(t.id),
                "jira_ref": t.jira_ref,
                "title": t.title,
                "estimated_hours": t.estimated_hours,
                "source": t.source,
                "category": t.category,
                "start_time": t.start_time.isoformat() if t.start_time else None,
                "end_time": t.end_time.isoformat() if t.end_time else None,
            }
            if is_meeting:
                # A meeting only counts as "attended" once it has a completed
                # session today; otherwise it's a scheduled/pending meeting.
                if not worked_today:
                    pending_meetings.append(bucket)
            else:
                # A work task that already has work recorded today is shown under
                # completed work (below), not pending — avoids double listing.
                if not worked_today:
                    pending_work.append(bucket)

        # 3. Build completed-work + attended-meeting views from completed_tasks.
        completed_work = []
        attended_meetings = []
        worked_hours = 0.0
        for c in completed_today:
            hours = float(c.hours_worked or 0.0)
            worked_hours += hours
            is_meeting = (c.category or "").lower() in _MEETING_CATEGORIES
            entry = {
                "task_id": str(c.todo_task_id) if c.todo_task_id else None,
                "jira_ref": c.jira_ref,
                "title": c.title,
                "hours": hours,
                "logged_to_timesheet": bool(c.logged_to_timesheet),
            }
            if is_meeting:
                entry["duration_hours"] = hours
                entry["attended"] = True
                attended_meetings.append(entry)
            else:
                completed_work.append(entry)

        remaining = max(TARGET_HOURS - worked_hours, 0.0)
        utilisation = round((worked_hours / TARGET_HOURS * 100.0), 1) if TARGET_HOURS else 0.0

        return {
            "date": target.isoformat(),
            "pending_tasks": pending_work,
            "pending_meetings": pending_meetings,
            "completed_work": completed_work,
            "attended_meetings": attended_meetings,
            "worked_hours": round(worked_hours, 2),
            "target_hours": TARGET_HOURS,
            "remaining_hours": round(remaining, 2),
            "utilisation_percent": utilisation,
        }

    async def _completed_today(self, user_id: UUID, target: date) -> list[CompletedTask]:
        stmt = (
            select(CompletedTask)
            .where(
                and_(
                    CompletedTask.user_id == user_id,
                    CompletedTask.work_date == target,
                )
            )
            .order_by(CompletedTask.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _active_tasks(self, user_id: UUID) -> list[ToDoTask]:
        stmt = (
            select(ToDoTask)
            .where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status == "active",
                )
            )
            .order_by(ToDoTask.created_at.desc())
            .limit(100)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
