"""Action Executor — executes LLM-decided actions against the todo_tasks table.

Handles: add_task, complete_task, cancel_task, update_hours, log_to_timesheet, refresh_tasks.
Each action executes independently — failures in one don't block others.
Builds a combined response with ✅/❌ prefixes for each action result.
"""

import logging
import uuid
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo_task import ToDoTask

logger = logging.getLogger("app.services.action_executor")


class ActionExecutor:
    """Executes actions from LLM responses against the todo_tasks and timesheet tables."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id

    async def execute(self, llm_response: dict) -> str:
        """Execute all actions from the LLM response and build combined reply.

        Args:
            llm_response: Parsed LLM response with 'acknowledgment' and 'actions'.

        Returns:
            Combined response text with acknowledgment + action results.
        """
        parts = []

        # Add LLM acknowledgment
        ack = llm_response.get("acknowledgment", "")
        if ack:
            parts.append(ack)

        # Execute each action sequentially
        actions = llm_response.get("actions", [])
        for action in actions:
            result = await self._execute_single(action)
            if result:
                parts.append(result)

        return "\n\n".join(parts)

    async def _execute_single(self, action: dict) -> str:
        """Execute a single action and return the result message."""
        action_type = action.get("type", "")
        success_msg = action.get("success_msg", "Done.")

        try:
            if action_type == "add_task":
                await self._add_task(action)
                return f"✅ {success_msg}"

            elif action_type == "complete_task":
                found = await self._complete_task(action)
                if found:
                    return f"✅ {success_msg}"
                else:
                    return f"⚠️ Could not find task to complete: {action.get('external_id', 'unknown')}"

            elif action_type == "cancel_task":
                found = await self._cancel_task(action)
                if found:
                    return f"✅ {success_msg}"
                else:
                    return f"⚠️ Could not find task to cancel: {action.get('external_id', 'unknown')}"

            elif action_type == "update_hours":
                found = await self._update_hours(action)
                if found:
                    return f"✅ {success_msg}"
                else:
                    return f"⚠️ Could not find task to update: {action.get('external_id', 'unknown')}"

            elif action_type == "log_to_timesheet":
                summary = await self._log_to_timesheet()
                return f"✅ {success_msg}\n{summary}"

            elif action_type == "log_specific_to_timesheet":
                summary = await self._log_specific_to_timesheet(action)
                return f"✅ {success_msg}\n{summary}"

            elif action_type == "refresh_tasks":
                count = await self._refresh_tasks()
                return f"✅ {success_msg} ({count} tasks synced)"

            elif action_type == "delete_from_timesheet":
                found = await self._delete_from_timesheet(action)
                if found:
                    return f"✅ {success_msg}"
                else:
                    return f"⚠️ Could not find that entry in your timesheet to delete."

            elif action_type == "delete_all_from_timesheet":
                count = await self._delete_all_from_timesheet()
                if count > 0:
                    return f"✅ {success_msg} ({count} entries removed)"
                else:
                    return f"ℹ️ No entries found in today's timesheet to delete."

            else:
                logger.warning("Unknown action type: %s", action_type)
                return f"⚠️ Unknown action: {action_type}"

        except Exception as e:
            logger.error("Action '%s' failed: %s", action_type, e, exc_info=True)
            return f"❌ Failed to execute {action_type}: {str(e)}"

    async def _add_task(self, action: dict):
        """Add a manual task to todo_tasks with cross-source deduplication.

        Before adding, checks if a task with similar title or jira_ref
        already exists from ANY source. If it does, skip the add.
        """
        title = action.get("title", "Manual task")
        hours = action.get("hours", 1.0)
        category = action.get("category", "manual_activity")
        task_type = action.get("task_type", "do_today")
        jira_ref = action.get("jira_ref")

        # Cross-source deduplication: check if similar task already exists
        existing = await self._find_similar_task(title, jira_ref)
        if existing:
            logger.info("Skipping add — similar task already exists: '%s'", existing.title)
            # Update hours if the user specified new hours
            if hours and hours != existing.estimated_hours:
                existing.actual_hours = hours
                existing.updated_at = datetime.utcnow()
                await self.db.flush()
            return  # Don't create duplicate

        external_id = f"manual-{uuid.uuid4().hex[:8]}"

        new_task = ToDoTask(
            user_id=self.user_id,
            source="user_input",
            external_id=external_id,
            title=title,
            description=title,
            project_name=jira_ref or "Manual",
            jira_ref=jira_ref,
            estimated_hours=hours,
            actual_hours=hours,
            start_time=datetime.utcnow(),
            status="active",
            task_type=task_type,
            category=category,
            confidence="medium",
            fetched_at=datetime.utcnow(),
        )
        self.db.add(new_task)
        await self.db.flush()
        logger.info("Added manual task '%s' (%.1fh) for user=%s", title, hours, self.user_id)

    async def _find_similar_task(self, title: str, jira_ref: str | None) -> ToDoTask | None:
        """Find an existing task that matches by jira_ref or title similarity.

        Checks across ALL sources (jira, calendar, teams, manual).
        Returns the matching task if found, None otherwise.
        """
        # Check by jira_ref first (exact match)
        if jira_ref:
            stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == self.user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                    or_(
                        ToDoTask.jira_ref == jira_ref,
                        ToDoTask.external_id == jira_ref,
                    ),
                )
            )
            result = await self.db.execute(stmt)
            existing = result.scalar_one_or_none()
            if existing:
                return existing

        # Check by title similarity (contains match)
        if title and len(title) > 3:
            # Extract core keywords (ignore brackets, refs)
            import re
            clean_title = re.sub(r'\[.*?\]', '', title).strip()
            if clean_title:
                stmt = select(ToDoTask).where(
                    and_(
                        ToDoTask.user_id == self.user_id,
                        ToDoTask.status.in_(["active", "completed"]),
                        or_(
                            ToDoTask.title.ilike(f"%{clean_title}%"),
                            ToDoTask.description.ilike(f"%{clean_title}%"),
                        ),
                    )
                )
                result = await self.db.execute(stmt)
                existing = result.scalar_one_or_none()
                if existing:
                    return existing

        return None

    async def _complete_task(self, action: dict) -> bool:
        """Mark a task as completed or log partial hours.

        If hours < estimated_hours → stays active (partial work logged)
        If hours >= estimated_hours → status='completed'
        If no estimated_hours → status='completed' (assume full)
        """
        external_id = action.get("external_id", "")
        title_hint = action.get("title", "")
        hours = action.get("hours", None)

        # Find the todo_task using layered matching
        task = await self._find_task_for_completion(external_id, title_hint)

        if not task:
            return False

        # Determine hours: use provided hours, or estimated_hours (full completion)
        if hours is None or hours <= 0:
            hours = task.estimated_hours or 1.0

        # Update hours_worked_total
        task.hours_worked_total = (task.hours_worked_total or 0.0) + hours
        task.updated_at = datetime.utcnow()

        # Only mark as completed if total hours >= estimated (or no estimate = full completion)
        if task.estimated_hours and task.estimated_hours > 0:
            if task.hours_worked_total >= task.estimated_hours:
                task.status = "completed"
                task.completed_at = datetime.utcnow()
            # else: stays active (partial work)
        else:
            # No estimate — mark as completed
            task.status = "completed"
            task.completed_at = datetime.utcnow()

        await self.db.flush()
        logger.info(
            "Logged %.1fh on '%s' (total: %.1f/%.1f, status=%s) for user=%s",
            hours, task.title, task.hours_worked_total,
            task.estimated_hours or 0, task.status, self.user_id
        )
        return True

    async def _find_task_for_completion(self, external_id: str, title_hint: str) -> ToDoTask | None:
        """Find a todo_task using layered matching strategy.

        Tries in order:
        1. Exact external_id or jira_ref match
        2. external_id starts with the given value (prefix match)
        3. Title contains the search term (fuzzy)
        """
        # Strategy 1: Exact match on external_id or jira_ref
        if external_id:
            stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == self.user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                    or_(
                        ToDoTask.external_id == external_id,
                        ToDoTask.jira_ref == external_id,
                    ),
                )
            )
            result = await self.db.execute(stmt)
            task = result.scalars().first()
            if task:
                return task

        # Strategy 2: Prefix/contains match on external_id
        if external_id:
            stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == self.user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                    ToDoTask.external_id.ilike(f"{external_id}%"),
                )
            )
            result = await self.db.execute(stmt)
            task = result.scalars().first()
            if task:
                return task

        # Strategy 3: Title-based fuzzy match
        search_term = title_hint or external_id
        if search_term:
            # Remove common prefixes like "cal-", "[SCRUM-xxx]" for better matching
            import re
            clean_search = re.sub(r'^cal-|^\[.*?\]\s*', '', search_term).strip()
            if clean_search and len(clean_search) >= 3:
                stmt = select(ToDoTask).where(
                    and_(
                        ToDoTask.user_id == self.user_id,
                        ToDoTask.status.in_(["active", "completed"]),
                        ToDoTask.title.ilike(f"%{clean_search}%"),
                    )
                )
                result = await self.db.execute(stmt)
                task = result.scalars().first()
                if task:
                    return task

        return None

    async def _cancel_task(self, action: dict) -> bool:
        """Cancel/remove a task. Returns True if found and updated."""
        external_id = action.get("external_id", "")
        title_hint = action.get("title", "")

        # Use layered matching
        task = await self._find_task_for_completion(external_id, title_hint)

        if task and task.status == "active":
            task.status = "cancelled"
            task.updated_at = datetime.utcnow()
            await self.db.flush()
            logger.info("Cancelled task '%s' for user=%s", task.title, self.user_id)
            return True
        return False

    async def _update_hours(self, action: dict) -> bool:
        """Update estimated hours on a task. Returns True if found."""
        external_id = action.get("external_id", "")
        actual_hours = action.get("actual_hours", 0.0)
        title_hint = action.get("title", "")

        # Use the same layered matching as _complete_task
        task = await self._find_task_for_completion(external_id, title_hint)

        if task:
            task.estimated_hours = actual_hours
            task.actual_hours = actual_hours
            task.updated_at = datetime.utcnow()
            await self.db.flush()
            logger.info("Updated hours for '%s' to %.1f for user=%s", task.title, actual_hours, self.user_id)
            return True
        return False

    async def _log_to_timesheet(self) -> str:
        """Log all completed todo_tasks (not yet logged) to timesheet_entries.

        Flow: todo_tasks (status=completed, logged=False) → timesheet_entries
        """
        from app.services.timesheet_service import TimesheetService
        from app.schemas.timesheet import TimesheetCreate
        import re

        # Get completed tasks not yet logged
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == self.user_id,
                ToDoTask.status == "completed",
                ToDoTask.logged_to_timesheet == False,
            )
        )
        result = await self.db.execute(stmt)
        tasks = list(result.scalars().all())

        if not tasks:
            return "No completed tasks to log. Mark tasks as completed first, then log your timesheet."

        timesheet_service = TimesheetService(db=self.db)
        logged_entries = []
        total_hours = 0.0

        for task in tasks:
            hours = task.hours_worked_total or task.estimated_hours or 0.0
            if hours <= 0:
                hours = 0.25

            hours = min(max(hours, 0.25), 24.0)

            # Build jira_ref
            jira_ref = task.jira_ref or "GEN-1"
            if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                jira_ref = jira_ref.upper().replace(" ", "")
                if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                    jira_ref = "GEN-1"

            description = task.title[:500] or "Activity"

            # Map task source to timesheet source
            task_source = task.source or "user_input"
            source_mapping = {
                "jira": "jira",
                "calendar": "calendar",
                "teams": "teams_call",
                "teams_call": "teams_call",
                "manual": "user_input",
                "user_input": "user_input",
                "kpi_kra": "kpi_kra",
            }
            timesheet_source = source_mapping.get(task_source, "user_input")

            try:
                ts_entry = TimesheetCreate(
                    entry_date=date.today(),
                    jira_ref=jira_ref,
                    description=description,
                    hours=hours,
                    source=timesheet_source,
                )
                await timesheet_service.create_entry(user_id=self.user_id, entry=ts_entry)

                task.logged_to_timesheet = True
                task.updated_at = datetime.utcnow()

                logged_entries.append({"title": task.title, "hours": hours})
                total_hours += hours

            except Exception as e:
                logger.error("Failed to log '%s' to timesheet: %s", task.title, e)
                logged_entries.append({"title": task.title, "hours": hours, "error": str(e)})

        await self.db.flush()

        if not logged_entries:
            return "No entries could be logged."

        success_lines = []
        failure_lines = []
        for le in logged_entries:
            if "error" in le:
                failure_lines.append(f"  ❌ {le['title']} — {le['hours']}h (failed: {le['error'][:60]})")
            else:
                success_lines.append(f"  • {le['title']} — {le['hours']}h")

        lines = []
        if success_lines:
            lines.extend(success_lines)
            lines.append(f"\n  Total: {total_hours:.1f}h logged for today.")
        if failure_lines:
            lines.append("\n  Failed entries:")
            lines.extend(failure_lines)

        if not success_lines and failure_lines:
            return "❌ Failed to log entries to timesheet:\n" + "\n".join(failure_lines)

        return "\n".join(lines)

    async def _log_specific_to_timesheet(self, action: dict) -> str:
        """Log specific tasks to timesheet by matching title/external_id.

        Only logs the tasks mentioned by the user, not all tasks.
        """
        from app.services.timesheet_service import TimesheetService
        from app.schemas.timesheet import TimesheetCreate
        import re

        # Get the task identifiers from the action
        task_titles = action.get("task_titles", [])  # List of title keywords
        external_ids = action.get("external_ids", [])  # List of external IDs

        if not task_titles and not external_ids:
            return "No specific tasks specified to log."

        # Find matching tasks in todo_tasks
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == self.user_id,
                ToDoTask.status.in_(["active", "completed"]),
                ToDoTask.logged_to_timesheet == False,
            )
        )
        result = await self.db.execute(stmt)
        all_tasks = list(result.scalars().all())

        # Filter to only matching tasks
        matching_tasks = []
        for task in all_tasks:
            title_lower = (task.title or "").lower()
            ext_id = (task.external_id or "").lower()
            jira_ref = (task.jira_ref or "").lower()

            matched = False
            for t in task_titles:
                if t.lower() in title_lower:
                    matched = True
                    break
            if not matched:
                for eid in external_ids:
                    if eid.lower() == ext_id or eid.lower() == jira_ref:
                        matched = True
                        break
            if matched:
                matching_tasks.append(task)

        if not matching_tasks:
            return "Could not find matching tasks to log."

        timesheet_service = TimesheetService(db=self.db)
        logged_entries = []
        total_hours = 0.0
        today = date.today()

        for task in matching_tasks:
            hours = task.actual_hours or task.estimated_hours or 0.25
            hours = min(max(hours, 0.25), 24.0)

            jira_ref = task.jira_ref or "GEN-1"
            if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                jira_ref = jira_ref.upper().replace(" ", "")
                if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                    jira_ref = "GEN-1"

            description = task.title[:500] or "Activity"

            # Map task source to timesheet source
            task_source = task.source or "user_input"
            source_mapping = {
                "jira": "jira",
                "calendar": "calendar",
                "teams": "teams_call",
                "teams_call": "teams_call",
                "manual": "user_input",
                "user_input": "user_input",
                "kpi_kra": "kpi_kra",
            }
            timesheet_source = source_mapping.get(task_source, "user_input")

            try:
                entry = TimesheetCreate(
                    entry_date=today,
                    jira_ref=jira_ref,
                    description=description,
                    hours=hours,
                    source=timesheet_source,
                )
                await timesheet_service.create_entry(user_id=self.user_id, entry=entry)
                task.logged_to_timesheet = True
                task.status = "completed"
                task.completed_at = datetime.utcnow()
                task.hours_worked_total = (task.hours_worked_total or 0.0) + hours
                task.updated_at = datetime.utcnow()
                logged_entries.append({"title": task.title, "hours": hours})
                total_hours += hours
            except Exception as e:
                logger.error("Failed to log specific task '%s': %s", task.title, e)
                logged_entries.append({"title": task.title, "hours": hours, "error": str(e)})

        await self.db.flush()

        if not logged_entries:
            return "No entries could be logged."

        lines = []
        for entry in logged_entries:
            if "error" in entry:
                lines.append(f"  ❌ {entry['title']} — {entry['hours']}h (failed)")
            else:
                lines.append(f"  • {entry['title']} — {entry['hours']}h")
        lines.append(f"\n  Total: {total_hours:.1f}h logged.")
        return "\n".join(lines)

    async def _refresh_tasks(self) -> int:
        """Trigger a fresh sync from external sources. Returns count of tasks synced."""
        from app.services.task_sync_service import TaskSyncService

        sync_service = TaskSyncService(self.db)
        result = await sync_service.sync_user_tasks(self.user_id)
        return result.get("new", 0) + result.get("updated", 0)

    async def _delete_from_timesheet(self, action: dict) -> bool:
        """Delete an entry from the timesheet_entries table.

        Matches by description keyword or jira_ref. Also resets the
        logged_to_timesheet flag on the corresponding todo_task so it
        can be re-logged if needed.

        Returns True if an entry was found and deleted.
        """
        from app.models.timesheet import TimesheetEntry
        from datetime import date as date_type

        description_hint = action.get("description", "")
        jira_ref_hint = action.get("jira_ref", "")
        entry_id = action.get("entry_id", "")

        today = date_type.today()

        # Build query to find the entry
        conditions = [
            TimesheetEntry.user_id == self.user_id,
            TimesheetEntry.entry_date == today,
        ]

        # Try matching by entry_id first, then jira_ref, then description
        if entry_id:
            stmt = select(TimesheetEntry).where(
                and_(TimesheetEntry.user_id == self.user_id, TimesheetEntry.id == entry_id)
            )
        elif jira_ref_hint:
            stmt = select(TimesheetEntry).where(
                and_(
                    TimesheetEntry.user_id == self.user_id,
                    TimesheetEntry.entry_date == today,
                    TimesheetEntry.jira_ref == jira_ref_hint,
                )
            )
        elif description_hint:
            stmt = select(TimesheetEntry).where(
                and_(
                    TimesheetEntry.user_id == self.user_id,
                    TimesheetEntry.entry_date == today,
                    TimesheetEntry.description.ilike(f"%{description_hint}%"),
                )
            )
        else:
            return False

        result = await self.db.execute(stmt)
        entry = result.scalar_one_or_none()

        if not entry:
            # Try broader match on description
            if description_hint:
                stmt2 = select(TimesheetEntry).where(
                    and_(
                        TimesheetEntry.user_id == self.user_id,
                        TimesheetEntry.entry_date == today,
                        or_(
                            TimesheetEntry.description.ilike(f"%{description_hint}%"),
                            TimesheetEntry.jira_ref.ilike(f"%{description_hint}%"),
                        ),
                    )
                )
                result2 = await self.db.execute(stmt2)
                entry = result2.scalar_one_or_none()

        if entry:
            # Delete the timesheet entry
            await self.db.delete(entry)

            # Reset logged_to_timesheet on matching todo_task
            matching_task_stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == self.user_id,
                    ToDoTask.logged_to_timesheet == True,
                    or_(
                        ToDoTask.title.ilike(f"%{entry.description[:50]}%"),
                        ToDoTask.jira_ref == entry.jira_ref if entry.jira_ref != "GEN-1" else False,
                    ),
                )
            )
            task_result = await self.db.execute(matching_task_stmt)
            matching_task = task_result.scalar_one_or_none()
            if matching_task:
                matching_task.logged_to_timesheet = False
                matching_task.updated_at = datetime.utcnow()

            await self.db.flush()
            logger.info("Deleted timesheet entry '%s' for user=%s", entry.description, self.user_id)
            return True

        return False

    async def _delete_all_from_timesheet(self) -> int:
        """Delete all of today's timesheet entries for the user.

        Also resets logged_to_timesheet=False on matching todo_tasks.
        Returns count of deleted entries.
        """
        from app.models.timesheet import TimesheetEntry
        from datetime import date as date_type
        from sqlalchemy import delete as sql_delete

        today = date_type.today()

        # Get all today's entries first (for resetting todo_tasks)
        stmt = select(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == self.user_id,
                TimesheetEntry.entry_date == today,
            )
        )
        result = await self.db.execute(stmt)
        entries = list(result.scalars().all())
        count = len(entries)

        if count == 0:
            return 0

        # Delete each entry and reset the todo_task flag
        for entry in entries:
            await self.db.delete(entry)
            # Reset logged flag on matching todo_task
            task_stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == self.user_id,
                    ToDoTask.logged_to_timesheet == True,
                )
            )
            task_result = await self.db.execute(task_stmt)
            tasks = task_result.scalars().all()
            for task in tasks:
                task.logged_to_timesheet = False
                task.updated_at = datetime.utcnow()

        await self.db.flush()
        logger.info("Deleted all %d timesheet entries for user=%s", count, self.user_id)
        return count
