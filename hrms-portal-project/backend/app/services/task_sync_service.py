"""TaskSyncService — fetches tasks from external sources and syncs to todo_tasks.

Responsible for calling Jira Cloud API, MS Graph (Calendar), and Teams Service,
then upserting results into the todo_tasks table. Runs on schedule (first chat + hourly)
rather than during chat interactions.

This replaces the old autonomous_pipeline's data collection that ran on every message.
"""

import asyncio
import logging
import uuid
from datetime import date, datetime, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo_task import ToDoTask
from app.agent.services.config_service import AgentConfigService

logger = logging.getLogger("app.services.task_sync")

# Story point to hours mapping (from config or defaults)
_config = AgentConfigService()


class TaskSyncService:
    """Service for syncing external task data into the todo_tasks table."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def sync_user_tasks(self, user_id: UUID) -> dict:
        """Fetch from all sources and sync to todo_tasks for a specific user.

        Returns counts: {"jira": N, "calendar": N, "teams": N, "new": N, "updated": N}
        """
        logger.info("TaskSyncService: starting sync for user=%s", user_id)

        # Fetch from all sources in parallel
        jira_tasks, calendar_tasks, teams_tasks = await asyncio.gather(
            self._fetch_jira(user_id),
            self._fetch_calendar(user_id),
            self._fetch_teams(user_id),
            return_exceptions=True,
        )

        # Handle exceptions from individual sources
        if isinstance(jira_tasks, Exception):
            logger.warning("Jira sync failed for user=%s: %s", user_id, jira_tasks)
            jira_tasks = []
        if isinstance(calendar_tasks, Exception):
            logger.warning("Calendar sync failed for user=%s: %s", user_id, calendar_tasks)
            calendar_tasks = []
        if isinstance(teams_tasks, Exception):
            logger.warning("Teams sync failed for user=%s: %s", user_id, teams_tasks)
            teams_tasks = []

        # Upsert all tasks
        all_tasks = jira_tasks + calendar_tasks + teams_tasks
        new_count = 0
        updated_count = 0

        for task_data in all_tasks:
            was_new = await self._upsert_task(user_id, task_data)
            if was_new:
                new_count += 1
            else:
                updated_count += 1

        await self.db.flush()

        result = {
            "jira": len(jira_tasks),
            "calendar": len(calendar_tasks),
            "teams": len(teams_tasks),
            "new": new_count,
            "updated": updated_count,
        }
        logger.info("TaskSyncService: sync complete for user=%s — %s", user_id, result)
        return result

    async def _fetch_jira(self, user_id: UUID) -> list[dict]:
        """Fetch Jira tickets and return normalized task dicts."""
        try:
            from app.services.jira_service import JiraService
            from app.config import get_settings

            settings = get_settings()
            jira_service = JiraService(settings=settings)

            # Invalidate cache to force fresh fetch from API
            await jira_service.invalidate_cache(user_id)

            tickets = await jira_service.get_user_tickets(user_id=user_id, days=7)

            sp_mapping = _config.get_story_point_mapping()
            tasks = []

            for ticket in tickets:
                t = ticket.to_dict() if hasattr(ticket, "to_dict") else ticket
                story_points = t.get("story_points")
                estimated_hours = sp_mapping.get(float(story_points), 0.0) if story_points else None

                # Determine status
                jira_status = t.get("status", "")
                if jira_status.lower() in ("done", "closed", "resolved"):
                    status = "completed"
                else:
                    status = "active"

                # Determine task_type
                task_type = "do_today" if status == "active" else "do_today"

                tasks.append({
                    "source": "jira",
                    "external_id": t.get("ticket_id", ""),
                    "title": f"[{t.get('ticket_id', '')}] {t.get('summary', 'Jira ticket')}",
                    "description": t.get("summary", ""),
                    "project_name": t.get("sprint_name") or t.get("project", ""),
                    "jira_ref": t.get("ticket_id", ""),
                    "estimated_hours": estimated_hours,
                    "story_points": story_points,
                    "category": "development",
                    "status": status,
                    "task_type": task_type,
                    "confidence": "high" if estimated_hours else "medium",
                    "raw_data": t,
                })

            return tasks
        except Exception as e:
            logger.error("Jira fetch failed for user=%s: %s", user_id, e)
            return []

    async def _fetch_calendar(self, user_id: UUID) -> list[dict]:
        """Fetch calendar events and return normalized task dicts."""
        try:
            from app.services.calendar_service import CalendarService
            from app.config import get_settings

            settings = get_settings()
            calendar_service = CalendarService(settings=settings)
            today = date.today()
            # First try today only
            events = await calendar_service.get_events(user_id=user_id, start=today, end=today)
            # If no events today, fetch past 7 days to catch recent events
            if not events:
                start_date = today - timedelta(days=7)
                events = await calendar_service.get_events(user_id=user_id, start=start_date, end=today)

            tasks = []
            for event in events:
                e = event.to_dict() if hasattr(event, "to_dict") else event
                start_str = e.get("start_time", "")
                end_str = e.get("end_time", "")

                # Calculate duration
                estimated_hours = None
                start_time = None
                end_time = None
                try:
                    start_time = datetime.fromisoformat(start_str) if start_str else None
                    end_time = datetime.fromisoformat(end_str) if end_str else None
                    if start_time and end_time:
                        duration_seconds = (end_time - start_time).total_seconds()
                        estimated_hours = round(duration_seconds / 3600.0, 2)
                except (ValueError, TypeError):
                    pass

                # Skip all-day events (> 8 hours)
                if estimated_hours and estimated_hours >= 8.0:
                    continue

                # Online/Teams meetings are handled by _fetch_teams (from the same
                # real Graph calendar) so they are categorized as Teams meetings.
                # Skip them here to avoid duplicate todo_tasks.
                if e.get("is_online_meeting"):
                    continue

                # Keep all meetings as "active" — don't auto-complete based on time
                # The user should explicitly confirm attendance via chat
                status = "active"
                # Track if the meeting time has passed (for LLM context)
                is_past = end_time and end_time < datetime.now()

                event_name = e.get("name", "") or e.get("event_name", "") or "Calendar Event"
                # Use short, LLM-friendly external_id
                # Prefer actual event ID if available, otherwise generate short sequential ID
                event_id = e.get("id", "")
                if not event_id:
                    # Generate short ID from event name (slugified)
                    slug = event_name.lower().replace(" ", "-").replace(":", "")[:30]
                    event_id = f"cal-{slug}"

                tasks.append({
                    "source": "calendar",
                    "external_id": event_id,
                    "title": event_name,
                    "description": f"Meeting: {event_name}" + (" (past time — confirm attendance)" if is_past else ""),
                    "project_name": "Meeting",
                    "jira_ref": None,
                    "estimated_hours": estimated_hours,
                    "start_time": start_time,
                    "end_time": end_time,
                    "category": "meeting",
                    "status": status,
                    "task_type": "do_today",
                    "confidence": "high",
                    "raw_data": e,
                })

            return tasks
        except Exception as e:
            logger.error("Calendar fetch failed for user=%s: %s", user_id, e)
            return []

    async def _fetch_teams(self, user_id: UUID) -> list[dict]:
        """Derive Teams meetings from the user's real Microsoft 365 calendar.

        Per the migration to real Microsoft Graph, Teams meetings are detected
        from calendar events flagged as online meetings (isOnlineMeeting /
        onlineMeeting) rather than from a separate Teams API or mock service.
        This keeps the existing get_teams_meetings tool working while sourcing
        data from real Graph.
        """
        try:
            from app.services.calendar_service import CalendarService
            from app.config import get_settings

            settings = get_settings()
            calendar_service = CalendarService(settings=settings)
            today = date.today()
            events = await calendar_service.get_events(
                user_id=user_id, start=today, end=today
            )
            if not events:
                start_date = today - timedelta(days=7)
                events = await calendar_service.get_events(
                    user_id=user_id, start=start_date, end=today
                )

            tasks = []
            for event in events:
                e = event.to_dict() if hasattr(event, "to_dict") else event
                if not e.get("is_online_meeting"):
                    continue

                meeting_name = e.get("name", "") or "Teams Meeting"
                start_str = e.get("start_time", "")
                end_str = e.get("end_time", "")

                estimated_hours = None
                start_time = None
                end_time = None
                try:
                    start_time = datetime.fromisoformat(start_str) if start_str else None
                    end_time = datetime.fromisoformat(end_str) if end_str else None
                    if start_time and end_time:
                        estimated_hours = round(
                            (end_time - start_time).total_seconds() / 3600.0, 2
                        )
                except (ValueError, TypeError):
                    pass

                # Skip all-day events (> 8 hours)
                if estimated_hours and estimated_hours >= 8.0:
                    continue

                provider = e.get("online_meeting_provider", "") or "teams"
                # Short, stable external_id for dedup.
                slug = meeting_name.lower().replace(" ", "-").replace(":", "")[:30]
                meeting_id = f"teams-{slug}-{start_str[:10]}"

                tasks.append({
                    "source": "teams_call",
                    "external_id": meeting_id,
                    "title": meeting_name,
                    "description": f"Teams meeting: {meeting_name}",
                    "project_name": "Meeting",
                    "jira_ref": None,
                    "estimated_hours": estimated_hours,
                    "start_time": start_time,
                    "end_time": end_time,
                    "category": "meeting",
                    # Keep meetings active — user confirms attendance explicitly.
                    "status": "active",
                    "task_type": "do_today",
                    "confidence": "high",
                    "raw_data": {"provider": provider, **e},
                })

            return tasks
        except Exception as e:
            logger.error("Teams (from calendar) fetch failed for user=%s: %s", user_id, e)
            return []

    async def _upsert_task(self, user_id: UUID, task_data: dict) -> bool:
        """Upsert a single task into todo_tasks. Returns True if new, False if updated.

        Performs cross-source deduplication: if a task with the same jira_ref
        already exists from another source, skip the insert.
        """
        source = task_data["source"]
        external_id = task_data.get("external_id", "")

        if not external_id:
            external_id = f"{source}-{uuid.uuid4().hex[:8]}"

        # Check if exists by same source + external_id
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.source == source,
                ToDoTask.external_id == external_id,
            )
        )
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        now = datetime.utcnow()

        if existing:
            # Update existing — only update if source data changed
            existing.title = task_data.get("title", existing.title)
            existing.description = task_data.get("description", existing.description)
            existing.estimated_hours = task_data.get("estimated_hours") or existing.estimated_hours
            existing.start_time = task_data.get("start_time") or existing.start_time
            existing.end_time = task_data.get("end_time") or existing.end_time
            existing.story_points = task_data.get("story_points") or existing.story_points
            existing.raw_data = task_data.get("raw_data") or existing.raw_data
            existing.fetched_at = now
            existing.updated_at = now
            # Only update status from source if task hasn't been manually modified
            if existing.source != "manual":
                source_status = task_data.get("status", "active")
                if source_status == "completed" and existing.status == "active":
                    existing.status = "completed"
                    existing.completed_at = now
            return False
        else:
            # Cross-source dedup: check if same jira_ref exists from another source
            jira_ref = task_data.get("jira_ref")
            if jira_ref:
                cross_stmt = select(ToDoTask).where(
                    and_(
                        ToDoTask.user_id == user_id,
                        ToDoTask.status.in_(["active", "completed"]),
                        or_(
                            ToDoTask.jira_ref == jira_ref,
                            ToDoTask.external_id == jira_ref,
                        ),
                    )
                )
                cross_result = await self.db.execute(cross_stmt)
                cross_existing = cross_result.scalar_one_or_none()
                if cross_existing:
                    # Already exists from another source — skip
                    logger.debug(
                        "Skipping duplicate: '%s' already exists as '%s' from source=%s",
                        task_data.get("title"),
                        cross_existing.title,
                        cross_existing.source,
                    )
                    return False

            # Insert new
            new_task = ToDoTask(
                user_id=user_id,
                source=source,
                external_id=external_id,
                title=task_data.get("title", "Task"),
                description=task_data.get("description"),
                project_name=task_data.get("project_name"),
                jira_ref=task_data.get("jira_ref"),
                estimated_hours=task_data.get("estimated_hours"),
                actual_hours=task_data.get("actual_hours"),
                start_time=task_data.get("start_time"),
                end_time=task_data.get("end_time"),
                status=task_data.get("status", "active"),
                task_type=task_data.get("task_type", "do_today"),
                story_points=task_data.get("story_points"),
                category=task_data.get("category"),
                confidence=task_data.get("confidence", "high"),
                raw_data=task_data.get("raw_data"),
                fetched_at=now,
            )
            self.db.add(new_task)
            return True
