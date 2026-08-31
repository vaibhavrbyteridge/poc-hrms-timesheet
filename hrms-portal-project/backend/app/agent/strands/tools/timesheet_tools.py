"""Timesheet-related Strands tools.

Tools for managing timesheet entries - the official logged work records.
"""

import logging
from datetime import date
from typing import List, Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.timesheet")


@tool
def retrieve_timesheet(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> str:
    """Retrieve existing timesheet entries for the user.

    Use this tool when the user asks about:
    - What's in their timesheet
    - What's already logged
    - Their timesheet entries for a specific period
    - Checking if something is logged

    Args:
        start_date: Start date in YYYY-MM-DD format. Defaults to today.
        end_date: End date in YYYY-MM-DD format. Defaults to start_date.

    Returns:
        A formatted string listing timesheet entries with jira_ref,
        description, hours, and status.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date
    
    # Parse dates
    try:
        start = date.fromisoformat(start_date) if start_date else target
        end = date.fromisoformat(end_date) if end_date else start
    except ValueError as e:
        return f"Invalid date format. Please use YYYY-MM-DD. Error: {e}"
    
    logger.info(
        "retrieve_timesheet called for user=%s, range=%s to %s",
        user_id, start, end
    )
    
    try:
        entries = run_async(
            _fetch_timesheet_entries(user_id, start, end)
        )
        
        if not entries:
            return f"No timesheet entries found for {start.isoformat()}" + (
                f" to {end.isoformat()}" if end != start else ""
            ) + "."
        
        # Format entries
        date_label = start.strftime("%A, %d %b %Y")
        if end != start:
            date_label = f"{start.strftime('%d %b')} – {end.strftime('%d %b %Y')}"
        
        lines = [f"**📝 Timesheet — {date_label}**\n"]
        total_hours = 0.0
        
        # Group by status
        approved = []
        submitted = []
        draft = []
        
        for entry in entries:
            status = entry.get("status", "draft")
            if status == "approved":
                approved.append(entry)
            elif status == "submitted":
                submitted.append(entry)
            else:
                draft.append(entry)
        
        def format_entry(entry):
            nonlocal total_hours
            jira_ref = entry.get("jira_ref", "GEN-1")
            description = entry.get("description", "")[:80]
            hours = entry.get("hours", 0)
            source = entry.get("source", "")
            
            total_hours += hours
            
            source_icon = {
                "jira": "🔧",
                "calendar": "🗓",
                "teams_call": "📞",
                "kpi_kra": "🎯",
                "user_input": "✍️",
            }.get(source, "•")
            
            return f"  {source_icon} [{jira_ref}] {description} — **{hours} h**"
        
        if approved:
            lines.append(f"**✓ Approved** ({len(approved)} entries)")
            for e in approved:
                lines.append(format_entry(e))
            lines.append("")
        
        if submitted:
            lines.append(f"**⏳ Submitted** ({len(submitted)} entries)")
            for e in submitted:
                lines.append(format_entry(e))
            lines.append("")
        
        if draft:
            lines.append(f"**○ Draft** ({len(draft)} entries)")
            for e in draft:
                lines.append(format_entry(e))
            lines.append("")
        
        # Summary
        lines.append("───────────────────────────")
        lines.append(f"**Total logged: {total_hours:.1f} h**")
        
        remaining = 8.0 - total_hours
        if remaining > 0:
            lines.append(f"Gap to 8 h target: {remaining:.1f} h ⚠️")
        elif remaining < 0:
            lines.append(f"Over target by: {-remaining:.1f} h")
        else:
            lines.append("8 h target reached ✓")
        lines.append("───────────────────────────")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to retrieve timesheet: %s", e, exc_info=True)
        return f"Unable to retrieve timesheet entries: {str(e)}"


@tool
def log_tasks_to_timesheet() -> str:
    """Log all completed tasks to the timesheet.

    IMPORTANT: This is a WRITE operation. Only call this AFTER the user
    has confirmed they want to log their tasks to the timesheet.

    Use this tool when:
    - The user says "log my timesheet"
    - The user says "save all" or "log everything"
    - The user confirms they want to log ALL completed tasks

    Returns:
        Summary of logged entries with total hours.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info("log_tasks_to_timesheet called for user=%s", user_id)
    
    try:
        result = run_async(_log_all_tasks(user_id))
        
        if result.get("nothing_to_log"):
            return (
                "No completed tasks to log. "
                "Mark tasks as completed first, then log your timesheet."
            )
        
        logged = result.get("logged", [])
        failed = result.get("failed", [])
        total_hours = result.get("total_hours", 0)
        
        lines = ["✅ Timesheet entries created:\n"]
        
        for entry in logged:
            lines.append(f"• {entry['title']} — {entry['hours']}h")
        
        lines.append(f"\n**Total: {total_hours:.1f}h logged**")
        
        if failed:
            lines.append("\n⚠️ Failed to log:")
            for entry in failed:
                lines.append(f"• {entry['title']}: {entry.get('error', 'Unknown error')}")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to log tasks: %s", e, exc_info=True)
        return f"❌ Failed to log tasks to timesheet: {str(e)}"


@tool
def log_specific_to_timesheet(task_identifiers: List[str]) -> str:
    """Log specific tasks to the timesheet by their identifiers.

    IMPORTANT: This is a WRITE operation. Only call this AFTER the user
    has confirmed they want to log these specific tasks.

    Use this tool when:
    - The user says "log only X" or "add X to timesheet"
    - The user wants to log specific tasks, not all of them

    Args:
        task_identifiers: List of task external_ids, jira_refs, or titles to log.

    Returns:
        Summary of logged entries.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info(
        "log_specific_to_timesheet called for user=%s: identifiers=%s",
        user_id, task_identifiers
    )
    
    try:
        result = run_async(
            _log_specific_tasks(user_id, task_identifiers)
        )
        
        if result.get("not_found"):
            return f"Could not find tasks matching: {', '.join(task_identifiers)}"
        
        logged = result.get("logged", [])
        failed = result.get("failed", [])
        total_hours = result.get("total_hours", 0)
        
        if not logged and not failed:
            return "No matching tasks found to log."
        
        lines = ["✅ Logged to timesheet:\n"]
        
        for entry in logged:
            lines.append(f"• {entry['title']} — {entry['hours']}h")
        
        lines.append(f"\n**Total: {total_hours:.1f}h**")
        
        if failed:
            lines.append("\n⚠️ Failed to log:")
            for entry in failed:
                lines.append(f"• {entry['title']}")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to log specific tasks: %s", e, exc_info=True)
        return f"❌ Failed to log tasks: {str(e)}"


@tool
def delete_from_timesheet(
    identifier: str,
) -> str:
    """Delete a specific entry from the timesheet.

    IMPORTANT: This is a WRITE operation. Only call this AFTER the user
    has confirmed they want to delete this entry.

    Use this tool when:
    - The user says "remove X from timesheet"
    - The user says "delete X from timesheet"
    - The user says "I didn't actually do X"

    Args:
        identifier: The jira_ref, description keyword, or entry ID to match.

    Returns:
        Confirmation message about the deleted entry.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info(
        "delete_from_timesheet called for user=%s: identifier=%s",
        user_id, identifier
    )
    
    try:
        result = run_async(
            _delete_timesheet_entry(user_id, identifier)
        )
        
        if not result.get("found"):
            return f"⚠️ Could not find timesheet entry matching '{identifier}'."
        
        deleted_desc = result.get("description", identifier)
        return f"✅ Deleted '{deleted_desc}' from timesheet."
        
    except Exception as e:
        logger.error("Failed to delete entry: %s", e, exc_info=True)
        return f"❌ Failed to delete entry: {str(e)}"


@tool
def delete_all_from_timesheet() -> str:
    """Delete all of today's timesheet entries.

    IMPORTANT: This is a DESTRUCTIVE WRITE operation. Only call this AFTER
    the user has EXPLICITLY confirmed they want to delete ALL entries.

    Use this tool when:
    - The user says "delete all" or "clear my timesheet"
    - The user says "remove all entries"
    - The user explicitly confirms they want to clear everything

    Returns:
        Confirmation message with count of deleted entries.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date
    
    logger.info(
        "delete_all_from_timesheet called for user=%s, date=%s",
        user_id, target
    )
    
    try:
        result = run_async(
            _delete_all_entries(user_id, target)
        )
        
        count = result.get("count", 0)
        
        if count == 0:
            return "ℹ️ No timesheet entries found to delete."
        
        return f"✅ Deleted {count} timesheet entries for {target.isoformat()}."
        
    except Exception as e:
        logger.error("Failed to delete all entries: %s", e, exc_info=True)
        return f"❌ Failed to delete entries: {str(e)}"


# Internal async functions

async def _fetch_timesheet_entries(user_id, start: date, end: date) -> list[dict]:
    """Fetch timesheet entries from the database."""
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.timesheet import TimesheetEntry
    
    async with get_async_session() as session:
        stmt = (
            select(TimesheetEntry)
            .where(
                and_(
                    TimesheetEntry.user_id == user_id,
                    TimesheetEntry.entry_date >= start,
                    TimesheetEntry.entry_date <= end,
                )
            )
            .order_by(TimesheetEntry.created_at.desc())
        )
        result = await session.execute(stmt)
        entries = result.scalars().all()
        
        return [
            {
                "id": str(e.id),
                "jira_ref": e.jira_ref,
                "description": e.description,
                "hours": float(e.hours),
                "status": e.status,
                "source": e.source,
                "entry_date": e.entry_date.isoformat(),
            }
            for e in entries
        ]


async def _log_all_tasks(user_id) -> dict:
    """Log all completed tasks to timesheet."""
    import re
    from datetime import datetime
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask
    from app.services.timesheet_service import TimesheetService
    from app.schemas.timesheet import TimesheetCreate
    
    async with get_async_session() as session:
        # Get tasks not yet logged (both active and completed)
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.logged_to_timesheet == False,
                ToDoTask.status.in_(["active", "completed"]),
            )
        )
        result = await session.execute(stmt)
        tasks = list(result.scalars().all())
        
        if not tasks:
            return {"nothing_to_log": True}
        
        timesheet_service = TimesheetService(db=session)
        logged = []
        failed = []
        total_hours = 0.0
        today = date.today()
        
        for task in tasks:
            hours = task.hours_worked_total or task.estimated_hours or 0.25
            hours = min(max(hours, 0.25), 24.0)
            
            # Build jira_ref
            jira_ref = task.jira_ref or "GEN-1"
            if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                jira_ref = jira_ref.upper().replace(" ", "")
                if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", jira_ref):
                    jira_ref = "GEN-1"
            
            description = task.title[:500] or "Activity"
            
            # Map source
            source_mapping = {
                "jira": "jira",
                "calendar": "calendar",
                "teams": "teams_call",
                "teams_call": "teams_call",
                "manual": "user_input",
                "user_input": "user_input",
                "kpi_kra": "kpi_kra",
            }
            source = source_mapping.get(task.source or "user_input", "user_input")
            
            try:
                ts_entry = TimesheetCreate(
                    entry_date=today,
                    jira_ref=jira_ref,
                    description=description,
                    hours=hours,
                    source=source,
                )
                await timesheet_service.create_entry(user_id=user_id, entry=ts_entry)
                
                task.logged_to_timesheet = True
                task.status = "completed"
                if not task.completed_at:
                    task.completed_at = datetime.utcnow()
                task.hours_worked_total = (task.hours_worked_total or 0.0) + hours
                task.updated_at = datetime.utcnow()
                
                logged.append({"title": task.title, "hours": hours})
                total_hours += hours
                
            except Exception as e:
                logger.error("Failed to log '%s': %s", task.title, e)
                failed.append({"title": task.title, "error": str(e)})
        
        await session.commit()
        
        return {
            "logged": logged,
            "failed": failed,
            "total_hours": total_hours,
        }


async def _log_specific_tasks(user_id, identifiers: list[str]) -> dict:
    """Log specific tasks by identifier."""
    import re
    from datetime import datetime
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.todo_task import ToDoTask
    from app.services.timesheet_service import TimesheetService
    from app.schemas.timesheet import TimesheetCreate
    
    async with get_async_session() as session:
        # Get tasks matching identifiers
        stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.status.in_(["active", "completed"]),
                ToDoTask.logged_to_timesheet == False,
            )
        )
        result = await session.execute(stmt)
        all_tasks = list(result.scalars().all())
        
        # Filter to matching tasks
        matching_tasks = []
        identifiers_lower = [i.lower() for i in identifiers]
        
        for task in all_tasks:
            title_lower = (task.title or "").lower()
            ext_id = (task.external_id or "").lower()
            jira_ref = (task.jira_ref or "").lower()
            
            matched = False
            for ident in identifiers_lower:
                if ident in title_lower or ident == ext_id or ident == jira_ref:
                    matched = True
                    break
            
            if matched:
                matching_tasks.append(task)
        
        if not matching_tasks:
            return {"not_found": True}
        
        timesheet_service = TimesheetService(db=session)
        logged = []
        failed = []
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
            
            source_mapping = {
                "jira": "jira",
                "calendar": "calendar",
                "teams": "teams_call",
                "teams_call": "teams_call",
                "manual": "user_input",
                "user_input": "user_input",
            }
            source = source_mapping.get(task.source or "user_input", "user_input")
            
            try:
                entry = TimesheetCreate(
                    entry_date=today,
                    jira_ref=jira_ref,
                    description=description,
                    hours=hours,
                    source=source,
                )
                await timesheet_service.create_entry(user_id=user_id, entry=entry)
                
                task.logged_to_timesheet = True
                task.status = "completed"
                task.completed_at = datetime.utcnow()
                task.hours_worked_total = (task.hours_worked_total or 0.0) + hours
                task.updated_at = datetime.utcnow()
                
                logged.append({"title": task.title, "hours": hours})
                total_hours += hours
                
            except Exception as e:
                logger.error("Failed to log specific task '%s': %s", task.title, e)
                failed.append({"title": task.title})
        
        await session.commit()
        
        return {
            "logged": logged,
            "failed": failed,
            "total_hours": total_hours,
        }


async def _delete_timesheet_entry(user_id, identifier: str) -> dict:
    """Delete a timesheet entry by identifier."""
    from datetime import datetime
    from sqlalchemy import and_, or_, select
    from app.database.engine import get_async_session
    from app.models.timesheet import TimesheetEntry
    from app.models.todo_task import ToDoTask
    
    today = date.today()
    
    async with get_async_session() as session:
        # Try to find the entry
        entry = None
        
        # Try by jira_ref
        stmt = select(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date == today,
                TimesheetEntry.jira_ref == identifier,
            )
        )
        result = await session.execute(stmt)
        entry = result.scalar_one_or_none()
        
        # Try by description
        if not entry:
            stmt = select(TimesheetEntry).where(
                and_(
                    TimesheetEntry.user_id == user_id,
                    TimesheetEntry.entry_date == today,
                    TimesheetEntry.description.ilike(f"%{identifier}%"),
                )
            )
            result = await session.execute(stmt)
            entry = result.scalar_one_or_none()
        
        if not entry:
            return {"found": False}
        
        description = entry.description
        
        # Reset logged flag on matching todo_task
        task_stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.logged_to_timesheet == True,
                or_(
                    ToDoTask.title.ilike(f"%{description[:50]}%"),
                    ToDoTask.jira_ref == entry.jira_ref if entry.jira_ref != "GEN-1" else False,
                ),
            )
        )
        task_result = await session.execute(task_stmt)
        matching_task = task_result.scalar_one_or_none()
        if matching_task:
            matching_task.logged_to_timesheet = False
            matching_task.updated_at = datetime.utcnow()
        
        # Delete the entry
        await session.delete(entry)
        await session.commit()
        
        return {"found": True, "description": description}


async def _delete_all_entries(user_id, target_date: date) -> dict:
    """Delete all timesheet entries for a date."""
    from datetime import datetime
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.timesheet import TimesheetEntry
    from app.models.todo_task import ToDoTask
    
    async with get_async_session() as session:
        # Get all entries for today
        stmt = select(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date == target_date,
            )
        )
        result = await session.execute(stmt)
        entries = list(result.scalars().all())
        
        if not entries:
            return {"count": 0}
        
        # Delete entries and reset todo_task flags
        for entry in entries:
            await session.delete(entry)
        
        # Reset all logged flags for this user
        task_stmt = select(ToDoTask).where(
            and_(
                ToDoTask.user_id == user_id,
                ToDoTask.logged_to_timesheet == True,
            )
        )
        task_result = await session.execute(task_stmt)
        tasks = task_result.scalars().all()
        for task in tasks:
            task.logged_to_timesheet = False
            task.updated_at = datetime.utcnow()
        
        await session.commit()
        
        return {"count": len(entries)}
