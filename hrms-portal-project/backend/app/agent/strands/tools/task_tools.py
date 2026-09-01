"""Task management Strands tools.

Tools for managing todo_tasks - the user's work activities synced from
external sources (Jira, Calendar, Teams) or created manually.
"""

import logging
from typing import Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.tasks")


@tool
def get_active_tasks() -> str:
    """Get a comprehensive view of today's work by syncing fresh data from all sources.

    This tool ALWAYS fetches the latest data from Jira, Calendar, and Teams,
    then returns a combined view of all tasks grouped by category.

    Use this tool when the user asks about:
    - What they have to do today
    - Their current tasks or activities
    - What's on their plate
    - Their todo list
    - Tasks that need to be logged
    - "What should I work on?"
    - Daily summary or overview

    Returns:
        A formatted string listing tasks grouped by category (Meetings,
        Development, Other) with status, estimated hours, and whether
        they've been logged to timesheet.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info("get_active_tasks called for user=%s — syncing then summarising", user_id)

    try:
        # Sync fresh data from external sources (Jira, Calendar, Teams) so the
        # todo list is current, then return the ONE canonical daily summary
        # (pending vs completed vs meetings, correctly deduplicated).
        try:
            run_async(_sync_tasks(user_id))
        except Exception as e:  # noqa: BLE001 - sync is best-effort
            logger.warning("Sync during get_active_tasks failed (using cached): %s", e)

        from app.agent.strands.tools.work_tools import _daily_summary, _format_summary

        summary = run_async(_daily_summary(user_id, target))
        # If truly nothing anywhere, give a helpful nudge.
        if (
            not summary.get("pending_tasks")
            and not summary.get("pending_meetings")
            and not summary.get("completed_work")
            and not summary.get("attended_meetings")
        ):
            return (
                "Nothing found for today from Jira, Calendar, or Teams. "
                "Tell me what you worked on and I'll record it."
            )
        return _format_summary(summary, target)
    except Exception as e:
        logger.error("Failed to load tasks: %s", e, exc_info=True)
        return f"Unable to retrieve tasks: {str(e)}"


@tool
def get_completed_tasks() -> str:
    """Retrieve tasks that have been marked as completed.

    Use this tool when the user asks about:
    - Their completed tasks
    - What they have finished
    - Tasks already done
    - "What did I complete?"

    Returns:
        A formatted list of completed tasks with hours and logged status.
    """
    ctx = get_user_context()
    user_id = ctx.user_id

    logger.info("get_completed_tasks called for user=%s", user_id)

    try:
        tasks = run_async(_load_completed_tasks(user_id))

        if not tasks:
            return "No completed tasks found. Mark tasks as completed when you finish them."

        lines = ["**✅ Completed Tasks:**\n"]
        total_hours = 0.0
        logged_count = 0

        for t in tasks:
            title = t.get("title", "Task")
            hours = t.get("hours_worked_total") or t.get("estimated_hours") or 0
            logged = t.get("logged_to_timesheet", False)
            jira_ref = t.get("jira_ref", "")
            category = t.get("category", "")

            total_hours += hours
            if logged:
                logged_count += 1

            logged_flag = " ✓ logged" if logged else " ○ not logged"
            ref_tag = f"[{jira_ref}] " if jira_ref else ""
            cat_icon = {"meeting": "🗓", "development": "💻", "code_review": "💻"}.get(
                category, "📂"
            )

            lines.append(f"  {cat_icon} {ref_tag}{title} — {hours} h{logged_flag}")

        lines.append("")
        lines.append("───────────────────────────")
        lines.append(f"**Total completed: {total_hours:.1f} h** ({len(tasks)} tasks)")
        lines.append(f"Logged to timesheet: {logged_count}/{len(tasks)}")
        if logged_count < len(tasks):
            lines.append(f"⚠️ {len(tasks) - logged_count} task(s) not yet logged to timesheet.")
        lines.append("───────────────────────────")

        return "\n".join(lines)

    except Exception as e:
        logger.error("Failed to load completed tasks: %s", e, exc_info=True)
        return f"Unable to retrieve completed tasks: {str(e)}"


@tool
def create_manual_task(
    title: str,
    hours: Optional[float] = 1.0,
    category: Optional[str] = "manual_activity",
    jira_ref: Optional[str] = None,
) -> str:
    """Create a manual task for work not captured by Jira/Calendar/Teams.

    Execute this tool immediately when the user mentions work they did
    that isn't already in their tasks. No confirmation needed.

    Use this tool when:
    - The user tells you about work they did that isn't in their tasks
    - The user wants to add a manual activity
    - The user says "I worked on X for Y hours"

    Args:
        title: Description of the task/activity.
        hours: Estimated hours worked. Default is 1.0.
        category: Category of work: 'meeting', 'development', 'code_review', 
                  or 'manual_activity'. Default is 'manual_activity'.
        jira_ref: Optional Jira ticket reference (e.g., 'SCRUM-123').

    Returns:
        Confirmation message about the created task.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info(
        "create_manual_task called for user=%s: title='%s', hours=%s",
        user_id, title, hours
    )
    
    try:
        result = run_async(
            _create_task(user_id, title, hours or 1.0, category or "manual_activity", jira_ref)
        )
        
        if result.get("skipped"):
            return f"Task '{title}' already exists. Updated hours to {hours}h."
        
        return f"✅ Created task: {title} — {hours}h"
        
    except Exception as e:
        logger.error("Failed to create task: %s", e, exc_info=True)
        return f"❌ Failed to create task: {str(e)}"


@tool
def complete_task(
    task_identifier: str,
    hours: Optional[float] = None,
) -> str:
    """Mark a task as completed and log hours worked.

    Execute this tool immediately when the user says they finished a task.
    No confirmation needed.

    Use this tool when:
    - The user says they finished or completed a task
    - The user wants to log hours against a specific task
    - The user confirms attendance at a meeting

    Args:
        task_identifier: The task external_id, jira_ref, or title to match.
        hours: Hours worked on this task. If not provided, uses estimated hours.

    Returns:
        Confirmation message about the completed task.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info(
        "complete_task called for user=%s: identifier='%s', hours=%s",
        user_id, task_identifier, hours
    )

    try:
        # Resolve the task first so we can default hours to its estimate and
        # give a clear not-found message.
        found = run_async(_lookup_task(user_id, task_identifier))
        if not found:
            return f"⚠️ Could not find task matching '{task_identifier}'."

        effective_hours = hours if hours is not None else (found.get("estimated_hours") or 1.0)

        # Delegate to the SINGLE canonical work path so the completed work is
        # recorded in completed_tasks (counted once in utilisation) and the task
        # is marked completed — consistent with record_work.
        from app.agent.strands.tools.work_tools import _record_work

        result = run_async(
            _record_work(
                user_id, target,
                task_identifier=task_identifier,
                title=None,
                hours=effective_hours,
                category=found.get("category"),
                jira_ref=found.get("jira_ref"),
                mark_completed=True,
            )
        )
        task_title = result.get("title", task_identifier)
        return f"✅ Completed '{task_title}' — {effective_hours:.2f}h recorded for today."
    except Exception as e:
        logger.error("Failed to complete task: %s", e, exc_info=True)
        return f"❌ Failed to complete task: {str(e)}"


@tool
def update_task_hours(
    task_identifier: str,
    new_hours: float,
) -> str:
    """Update the estimated hours for a task.

    Execute this tool immediately when the user wants to change hours.
    No confirmation needed.

    Use this tool when:
    - The user says they spent more/less time on a task
    - The user wants to adjust estimated hours

    Args:
        task_identifier: The task external_id, jira_ref, or title to match.
        new_hours: New hours estimate for the task.

    Returns:
        Confirmation message about the updated task.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info(
        "update_task_hours called for user=%s: identifier='%s', hours=%s",
        user_id, task_identifier, new_hours
    )
    
    try:
        result = run_async(
            _update_hours(user_id, task_identifier, new_hours)
        )
        
        if not result.get("found"):
            return f"⚠️ Could not find task matching '{task_identifier}'."
        
        task_title = result.get("title", task_identifier)
        return f"✅ Updated '{task_title}' to {new_hours}h"
        
    except Exception as e:
        logger.error("Failed to update task hours: %s", e, exc_info=True)
        return f"❌ Failed to update hours: {str(e)}"


@tool
def refresh_tasks() -> str:
    """Refresh tasks from external sources (Jira, Calendar, Teams).

    Execute this tool immediately when the user asks to sync.
    No confirmation needed.

    Use this tool when:
    - The user asks to check for new tasks
    - The user wants to sync from external sources
    - The user asks "any new tasks?"

    Returns:
        Summary of synced tasks.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info("refresh_tasks called for user=%s", user_id)
    
    try:
        result = run_async(_sync_tasks(user_id))
        
        jira_count = result.get("jira", 0)
        calendar_count = result.get("calendar", 0)
        teams_count = result.get("teams", 0)
        new_count = result.get("new", 0)
        updated_count = result.get("updated", 0)
        
        lines = ["✅ Task refresh complete:"]
        lines.append(f"• Jira: {jira_count} tasks")
        lines.append(f"• Calendar: {calendar_count} events")
        lines.append(f"• Teams: {teams_count} meetings")
        lines.append(f"• New tasks added: {new_count}")
        lines.append(f"• Existing tasks updated: {updated_count}")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to refresh tasks: %s", e, exc_info=True)
        return f"❌ Failed to refresh tasks: {str(e)}"


# Internal async functions

async def _sync_and_load_tasks(user_id) -> dict:
    """Sync from all external sources, then load tasks from the database.
    
    This ensures the user always gets fresh data from Jira, Calendar, and Teams.
    """
    from app.database.engine import get_async_session
    from app.services.task_sync_service import TaskSyncService
    from app.models.todo_task import ToDoTask
    from sqlalchemy import and_, select
    
    async with get_async_session() as session:
        # Step 1: Sync fresh data from all sources
        sync_service = TaskSyncService(session)
        try:
            sync_info = await sync_service.sync_user_tasks(user_id)
        except Exception as e:
            logger.warning("Task sync failed for user=%s: %s — using cached data", user_id, e)
            sync_info = {"jira": 0, "calendar": 0, "teams": 0, "new": 0, "updated": 0}
        
        # Step 2: Load only ACTIVE tasks from the database (things still to do)
        stmt = (
            select(ToDoTask)
            .where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status == "active",
                )
            )
            .order_by(ToDoTask.created_at.desc())
            .limit(50)
        )
        result = await session.execute(stmt)
        tasks = result.scalars().all()
        
        return {
            "tasks": [task.to_dict() for task in tasks],
            "sync": sync_info,
        }


async def _load_user_tasks(user_id) -> list[dict]:
    """Load tasks from the database."""
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask
    
    async with get_async_session() as session:
        stmt = (
            select(ToDoTask)
            .where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                )
            )
            .order_by(ToDoTask.created_at.desc())
            .limit(50)
        )
        result = await session.execute(stmt)
        tasks = result.scalars().all()
        return [task.to_dict() for task in tasks]


async def _load_completed_tasks(user_id) -> list[dict]:
    """Load completed tasks from the database."""
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask

    async with get_async_session() as session:
        stmt = (
            select(ToDoTask)
            .where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status == "completed",
                )
            )
            .order_by(ToDoTask.completed_at.desc())
            .limit(50)
        )
        result = await session.execute(stmt)
        tasks = result.scalars().all()
        return [task.to_dict() for task in tasks]


async def _create_task(user_id, title, hours, category, jira_ref) -> dict:
    """Create a new task in the database."""
    import uuid
    from datetime import datetime, timezone
    from sqlalchemy import and_, or_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask
    
    try:
        async with get_async_session() as session:
            # Check for existing similar task
            existing = await _find_similar_task(session, user_id, title, jira_ref)
            if existing:
                # Update hours instead of creating duplicate
                existing.estimated_hours = hours
                existing.actual_hours = hours
                existing.updated_at = datetime.now(timezone.utc)
                await session.commit()
                return {"skipped": True, "title": existing.title}
            
            # Create new task
            external_id = f"manual-{uuid.uuid4().hex[:8]}"
            new_task = ToDoTask(
                user_id=user_id,
                source="user_input",
                external_id=external_id,
                title=title,
                description=title,
                project_name=jira_ref or "Manual",
                jira_ref=jira_ref,
                estimated_hours=hours,
                actual_hours=hours,
                start_time=datetime.now(timezone.utc),
                status="active",
                task_type="do_today",
                category=category,
                confidence="medium",
                fetched_at=datetime.now(timezone.utc),
            )
            session.add(new_task)
            await session.commit()
            
            return {"created": True, "title": title}
    except Exception as e:
        logger.error("Database error creating task: %s", e, exc_info=True)
        raise RuntimeError(f"Failed to create task: {str(e)}")


async def _find_similar_task(session, user_id, title, jira_ref):
    """Find an existing task by jira_ref or title."""
    import re
    from sqlalchemy import and_, or_, select
    from app.models.todo_task import ToDoTask
    
    if jira_ref:
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.status.in_(["active", "completed"]),
                or_(
                    ToDoTask.jira_ref == jira_ref,
                    ToDoTask.external_id == jira_ref,
                ),
            )
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing:
            return existing
    
    if title and len(title) > 3:
        clean_title = re.sub(r'\[.*?\]', '', title).strip()
        if clean_title:
            stmt = select(ToDoTask).where(
                and_(
                    ToDoTask.user_id == user_id,
                    ToDoTask.status.in_(["active", "completed"]),
                    or_(
                        ToDoTask.title.ilike(f"%{clean_title}%"),
                        ToDoTask.description.ilike(f"%{clean_title}%"),
                    ),
                )
            ).limit(1)
            result = await session.execute(stmt)
            return result.scalars().first()
    
    return None


async def _lookup_task(user_id, identifier) -> dict | None:
    """Return a light dict for a matched task (or None) for the caller to use."""
    from app.database.engine import get_async_session

    if not identifier:
        return None
    async with get_async_session() as session:
        task = await _find_task_by_identifier(session, user_id, identifier)
        if not task:
            return None
        return {
            "id": str(task.id),
            "title": task.title,
            "jira_ref": task.jira_ref,
            "category": task.category,
            "estimated_hours": task.estimated_hours,
            "status": task.status,
        }


async def _complete_task(user_id, identifier, hours) -> dict:
    """Mark a task as completed."""
    from datetime import datetime, timezone
    from sqlalchemy import and_, or_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask
    
    try:
        async with get_async_session() as session:
            # Find the task
            task = await _find_task_by_identifier(session, user_id, identifier)
            
            if not task:
                return {"found": False}
            
            # Determine hours
            actual_hours = hours if hours is not None else (task.estimated_hours or 1.0)
            
            # Update hours worked
            task.hours_worked_total = (task.hours_worked_total or 0.0) + actual_hours
            task.updated_at = datetime.now(timezone.utc)
            
            # Determine if task is fully completed
            if task.estimated_hours and task.estimated_hours > 0:
                if task.hours_worked_total >= task.estimated_hours:
                    task.status = "completed"
                    task.completed_at = datetime.now(timezone.utc)
            else:
                task.status = "completed"
                task.completed_at = datetime.now(timezone.utc)
            
            await session.commit()
            
            return {
                "found": True,
                "title": task.title,
                "hours": actual_hours,
                "status": task.status,
                "hours_worked_total": task.hours_worked_total,
                "estimated_hours": task.estimated_hours,
            }
    except Exception as e:
        logger.error("Database error completing task: %s", e, exc_info=True)
        raise RuntimeError(f"Failed to complete task: {str(e)}")


async def _find_task_by_identifier(session, user_id, identifier):
    """Find a task by external_id, jira_ref, or title."""
    import re
    from sqlalchemy import and_, or_, select
    from app.models.todo_task import ToDoTask
    
    # Try exact match on external_id or jira_ref
    stmt = select(ToDoTask).where(
        and_(
            ToDoTask.user_id == user_id,
            ToDoTask.status.in_(["active", "completed"]),
            or_(
                ToDoTask.external_id == identifier,
                ToDoTask.jira_ref == identifier,
            ),
        )
    )
    result = await session.execute(stmt)
    task = result.scalars().first()
    if task:
        return task
    
    # Try prefix match
    stmt = select(ToDoTask).where(
        and_(
            ToDoTask.user_id == user_id,
            ToDoTask.status.in_(["active", "completed"]),
            ToDoTask.external_id.ilike(f"{identifier}%"),
        )
    )
    result = await session.execute(stmt)
    task = result.scalars().first()
    if task:
        return task
    
    # Try title match
    clean_search = re.sub(r'^cal-|^\[.*?\]\s*', '', identifier).strip()
    if clean_search and len(clean_search) >= 3:
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.status.in_(["active", "completed"]),
                ToDoTask.title.ilike(f"%{clean_search}%"),
            )
        )
        result = await session.execute(stmt)
        task = result.scalars().first()
        if task:
            return task
    
    return None


async def _update_hours(user_id, identifier, new_hours) -> dict:
    """Update hours for a task."""
    from datetime import datetime, timezone
    from app.database.engine import get_async_session
    
    try:
        async with get_async_session() as session:
            task = await _find_task_by_identifier(session, user_id, identifier)
            
            if not task:
                return {"found": False}
            
            task.estimated_hours = new_hours
            task.actual_hours = new_hours
            task.updated_at = datetime.now(timezone.utc)
            
            await session.commit()
            
            return {"found": True, "title": task.title}
    except Exception as e:
        logger.error("Database error updating hours: %s", e, exc_info=True)
        raise RuntimeError(f"Failed to update hours: {str(e)}")


async def _sync_tasks(user_id) -> dict:
    """Sync tasks from external sources."""
    from app.database.engine import get_async_session
    from app.services.task_sync_service import TaskSyncService
    
    async with get_async_session() as session:
        sync_service = TaskSyncService(session)
        return await sync_service.sync_user_tasks(user_id)
