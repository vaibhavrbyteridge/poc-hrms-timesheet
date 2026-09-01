"""Work-tracking Strands tools.

Distinguishes ACTUAL work done (completed_tasks) from the official timesheet
(timesheet_entries):
- record_work        → records actual work into completed_tasks (NOT timesheet)
- get_today_work     → lists today's completed_tasks
- get_today_utilisation → backend-computed utilisation for today
- log_completed_work_to_timesheet → pushes today's completed_tasks to timesheet

All calculations are performed in the backend; the LLM only restates numbers.
"""

import logging
from typing import Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.work")

EXPECTED_HOURS = 8.0  # POC daily target


@tool
def get_today_utilisation() -> str:
    """Get today's utilisation (hours worked vs the 8h target).

    The backend computes all numbers. Use this tool WHENEVER the user asks
    about utilisation, how much they've worked, or how much is left today.
    Do NOT compute utilisation yourself — always call this tool.

    Returns:
        A formatted string with worked/expected/remaining hours and percentage.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info("get_today_utilisation called for user=%s", user_id)

    try:
        worked = run_async(_sum_worked_hours(user_id, target))
        expected = EXPECTED_HOURS
        remaining = max(expected - worked, 0.0)
        pct = (worked / expected * 100.0) if expected else 0.0

        if pct < 75:
            verdict = "underutilised ⚠️"
        elif pct <= 112:
            verdict = "good ✓"
        else:
            verdict = "overutilised"

        return (
            f"**📊 Today's Utilisation ({target.strftime('%A, %d %b %Y')})**\n"
            f"  • Worked: **{worked:.2f} h**\n"
            f"  • Expected: {expected:.2f} h\n"
            f"  • Remaining: {remaining:.2f} h\n"
            f"  • Utilisation: **{pct:.0f}%** — {verdict}\n"
            f"\n(raw: worked={worked:.2f}, expected={expected:.2f}, "
            f"remaining={remaining:.2f}, pct={pct:.1f})"
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to compute utilisation: %s", e, exc_info=True)
        return f"Unable to compute utilisation: {str(e)}"


@tool
def get_daily_summary() -> str:
    """Get the canonical daily overview: meetings, pending work, completed work,
    and utilisation — all deduplicated and computed by the backend.

    Use this for: "what do I have to do today", "what should I work on today",
    "my day", "what's my status today". Present its sections naturally and omit
    empty ones. Do not re-list a task as pending if it appears under completed.

    Returns:
        A structured, human-readable daily summary.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date
    logger.info("get_daily_summary called for user=%s", user_id)
    try:
        summary = run_async(_daily_summary(user_id, target))
        return _format_summary(summary, target)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to build daily summary: %s", e, exc_info=True)
        return f"Unable to build today's summary: {str(e)}"


@tool
def get_remaining_work() -> str:
    """Answer "is there anything else I can do today?" / "what's still pending?".

    Returns only genuinely pending work (excludes completed tasks, attended
    meetings, and cancelled tasks) plus remaining capacity vs the 8h target.

    Returns:
        A concise view of what's left today and how much time remains.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date
    logger.info("get_remaining_work called for user=%s", user_id)
    try:
        s = run_async(_daily_summary(user_id, target))
        pending = s.get("pending_tasks", [])
        worked = s.get("worked_hours", 0.0)
        remaining = s.get("remaining_hours", 0.0)

        lines = []
        if worked > 0:
            lines.append(f"You've recorded {worked:.2f}h today; about {remaining:.2f}h left against your 8h target.")
        else:
            lines.append(f"You haven't recorded any work yet today ({remaining:.2f}h against your 8h target).")

        if not pending:
            lines.append("No pending work items remain.")
            return "\n".join(lines)

        lines.append("")
        lines.append("Still pending:")
        for t in pending:
            ref = f"{t['jira_ref']} — " if t.get("jira_ref") else ""
            lines.append(f"- {ref}{t.get('title', 'Task')}")
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to compute remaining work: %s", e, exc_info=True)
        return f"Unable to compute remaining work: {str(e)}"


@tool
def get_today_work() -> str:
    """List the actual work recorded for today (completed_tasks).

    Use this tool when the user asks:
    - What work have I done/recorded today?
    - What's ready to log to my timesheet?

    Returns:
        A formatted list of today's completed_tasks with hours and logged status.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info("get_today_work called for user=%s", user_id)

    try:
        rows = run_async(_fetch_today_work(user_id, target))
        if not rows:
            return (
                "No work recorded for today yet. Tell me what you worked on "
                "(e.g. \"I worked 2h on SCRUM-42\") and I'll record it."
            )

        lines = [f"**🧾 Work recorded today ({target.strftime('%A, %d %b %Y')})**\n"]
        total = 0.0
        pending = 0
        for r in rows:
            title = r.get("title") or "Activity"
            hours = r.get("hours_worked") or 0.0
            jira_ref = r.get("jira_ref")
            logged = r.get("logged_to_timesheet", False)
            total += hours
            if not logged:
                pending += 1
            ref = f"[{jira_ref}] " if jira_ref else ""
            flag = " ✓ in timesheet" if logged else " ○ not logged"
            lines.append(f"  • {ref}{title} — **{hours:.2f} h**{flag}")

        lines.append("")
        lines.append(f"**Total recorded: {total:.2f} h** ({pending} not yet in timesheet)")
        if pending:
            lines.append("Say \"add today's work to my timesheet\" to log it.")
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to list today's work: %s", e, exc_info=True)
        return f"Unable to retrieve today's work: {str(e)}"


@tool
def record_work(
    task_identifier: Optional[str] = None,
    title: Optional[str] = None,
    hours: float = 1.0,
    category: Optional[str] = None,
    jira_ref: Optional[str] = None,
    mark_completed: bool = False,
) -> str:
    """Record ACTUAL work done TODAY into completed_tasks (NOT the timesheet).

    This is the single canonical way to record actual work. Use it when the user
    says they worked on or finished something. It creates one work session for
    today and updates the task's progress; it does NOT create a timesheet entry.

    Set mark_completed=True ONLY when the user clearly indicates they FINISHED the
    task (e.g. "I finished X", "completed X", "X is done"). If they merely
    "worked on" / "spent time on" it, leave mark_completed=False so the task can
    stay pending.

    Args:
        task_identifier: An existing task's external_id, jira_ref, or title.
        title: Free-text description if there's no matching task.
        hours: Hours worked. Default 1.0.
        category: Optional work category.
        jira_ref: Optional Jira reference.
        mark_completed: True only if the user said the task is finished/done.

    Returns:
        Confirmation that work was recorded.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info(
        "record_work called for user=%s: identifier=%s, title=%s, hours=%s, completed=%s",
        user_id, task_identifier, title, hours, mark_completed,
    )

    if not task_identifier and not jira_ref and not title:
        return (
            "What did you work on? Tell me the task or a short description "
            "(and hours), e.g. \"I worked 2h on SCRUM-42\"."
        )

    try:
        result = run_async(
            _record_work(
                user_id, target, task_identifier, title, hours, category,
                jira_ref, mark_completed,
            )
        )
        recorded_title = result.get("title", title or task_identifier)
        recorded_hours = result.get("hours", hours)
        created_task = result.get("created_task", False)
        completed = result.get("completed", False)
        note = " (new task created)" if created_task else ""
        if completed:
            return (
                f"✅ Completed '{recorded_title}'{note} — recorded "
                f"**{recorded_hours:.2f} h** for today. Want me to add it to your timesheet?"
            )
        return (
            f"✅ Recorded **{recorded_hours:.2f} h** on '{recorded_title}'{note} "
            f"for today. The task is still pending. Want me to add it to your timesheet?"
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to record work: %s", e, exc_info=True)
        return f"❌ Failed to record work: {str(e)}"


@tool
def log_completed_work_to_timesheet() -> str:
    """Log today's recorded work (completed_tasks) to the timesheet.

    IMPORTANT: This is a WRITE operation. Only call AFTER the user confirms.

    Finds today's completed_tasks not yet logged, creates a TimesheetEntry for
    each, and marks them logged.

    Returns:
        Summary of logged entries and total hours.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info("log_completed_work_to_timesheet called for user=%s", user_id)

    try:
        result = run_async(_log_completed_work(user_id, target))
        if result.get("nothing_to_log"):
            return (
                "No recorded work to log for today. Tell me what you worked on "
                "first, then I can add it to your timesheet."
            )

        logged = result.get("logged", [])
        failed = result.get("failed", [])
        total_hours = result.get("total_hours", 0.0)

        lines = ["✅ Logged to timesheet:\n"]
        for entry in logged:
            lines.append(f"• {entry['title']} — {entry['hours']:.2f} h")
        lines.append(f"\n**Total: {total_hours:.2f} h logged**")
        if failed:
            lines.append("\n⚠️ Failed to log:")
            for entry in failed:
                lines.append(f"• {entry['title']}: {entry.get('error', 'error')}")
        return "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to log completed work: %s", e, exc_info=True)
        return f"❌ Failed to log work to timesheet: {str(e)}"


# Internal async helpers


async def _daily_summary(user_id, target) -> dict:
    from app.database.engine import get_async_session
    from app.services.daily_state_service import DailyStateService

    async with get_async_session() as session:
        return await DailyStateService(session).get_summary(user_id, target)


def _format_summary(s: dict, target) -> str:
    lines = [f"**Today's plan ({target.strftime('%A, %d %b %Y')})**\n"]

    meetings = (s.get("pending_meetings") or []) + [
        {"title": m.get("title"), "attended": True, "duration_hours": m.get("duration_hours")}
        for m in (s.get("attended_meetings") or [])
    ]
    if meetings:
        lines.append("**Meetings:**")
        for m in s.get("pending_meetings", []):
            lines.append(f"- {m.get('title', 'Meeting')}")
        for m in s.get("attended_meetings", []):
            lines.append(f"- {m.get('title', 'Meeting')} — attended ({m.get('hours', 0):.2f}h)")
        lines.append("")

    pending = s.get("pending_tasks", [])
    if pending:
        lines.append("**Pending work:**")
        for t in pending:
            ref = f"{t['jira_ref']} — " if t.get("jira_ref") else ""
            lines.append(f"- {ref}{t.get('title', 'Task')}")
        lines.append("")

    completed = s.get("completed_work", [])
    if completed:
        lines.append("**Completed today:**")
        for c in completed:
            ref = f"{c['jira_ref']} — " if c.get("jira_ref") else ""
            lines.append(f"- {ref}{c.get('title', 'Task')} — {c.get('hours', 0):.2f}h")
        lines.append("")
    elif not pending and not meetings:
        lines.append("Nothing scheduled or recorded yet today.")
        lines.append("")

    worked = s.get("worked_hours", 0.0)
    remaining = s.get("remaining_hours", 0.0)
    pct = s.get("utilisation_percent", 0.0)
    lines.append(
        f"**Summary:** {worked:.2f}h worked · {remaining:.2f}h remaining · "
        f"{pct:.0f}% of your 8h target."
    )
    return "\n".join(lines)


async def _sum_worked_hours(user_id, target) -> float:
    from sqlalchemy import and_, func, select
    from app.database.engine import get_async_session
    from app.models.completed_task import CompletedTask

    async with get_async_session() as session:
        stmt = select(func.coalesce(func.sum(CompletedTask.hours_worked), 0.0)).where(
            and_(
                CompletedTask.user_id == user_id,
                CompletedTask.work_date == target,
            )
        )
        result = await session.execute(stmt)
        return float(result.scalar() or 0.0)


async def _fetch_today_work(user_id, target) -> list[dict]:
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.completed_task import CompletedTask

    async with get_async_session() as session:
        stmt = (
            select(CompletedTask)
            .where(
                and_(
                    CompletedTask.user_id == user_id,
                    CompletedTask.work_date == target,
                )
            )
            .order_by(CompletedTask.created_at.desc())
        )
        result = await session.execute(stmt)
        return [c.to_dict() for c in result.scalars().all()]


async def _record_work(
    user_id, target, task_identifier, title, hours, category, jira_ref,
    mark_completed=False,
) -> dict:
    """Canonical write path for actual work.

    - Resolves (or creates) the todo_task.
    - Ensures EXACTLY ONE completed_tasks row per (task, day): if one already
      exists for today it is updated instead of inserting a duplicate. This is
      what prevents meetings (and repeated "I worked on X") from double-counting.
    - Recomputes todo_task.hours_worked_total from completed_tasks (never blindly
      accumulates, so re-statements don't inflate the total).
    - Marks the task completed only when mark_completed is True, OR when it's a
      meeting (attending a meeting completes that scheduled event).
    """
    import uuid
    from datetime import datetime
    from sqlalchemy import and_, func, select
    from app.database.engine import get_async_session
    from app.models.completed_task import CompletedTask
    from app.models.todo_task import ToDoTask
    from app.agent.strands.tools.task_tools import _find_task_by_identifier

    async with get_async_session() as session:
        task = None
        identifier = task_identifier or jira_ref
        if identifier:
            task = await _find_task_by_identifier(session, user_id, identifier)

        created_task = False
        if task is None:
            if not title:
                raise RuntimeError("No matching task and no title provided.")
            task = ToDoTask(
                user_id=user_id,
                source="user_input",
                external_id=f"manual-{uuid.uuid4().hex[:8]}",
                title=title,
                description=title,
                project_name=jira_ref or "Manual",
                jira_ref=jira_ref,
                estimated_hours=hours,
                status="active",
                task_type="do_today",
                category=category or "manual_activity",
                confidence="medium",
                fetched_at=datetime.utcnow(),
            )
            session.add(task)
            await session.flush()
            created_task = True

        is_meeting = (task.category or "").lower() == "meeting" or (
            task.source or ""
        ) in ("calendar", "teams_call")

        # De-dup: one completed_tasks row per (task, day). Update if it exists.
        existing_stmt = select(CompletedTask).where(
            and_(
                CompletedTask.user_id == user_id,
                CompletedTask.todo_task_id == task.id,
                CompletedTask.work_date == target,
            )
        )
        existing = (await session.execute(existing_stmt)).scalar_one_or_none()

        if existing:
            # For meetings, attendance is idempotent — keep the known duration.
            # For work, treat the latest stated hours as the session's hours.
            if not is_meeting:
                existing.hours_worked = hours
            existing.updated_at = datetime.utcnow()
        else:
            session.add(
                CompletedTask(
                    user_id=user_id,
                    todo_task_id=task.id,
                    title=task.title,
                    description=task.description,
                    jira_ref=task.jira_ref,
                    category=task.category or category,
                    hours_worked=hours,
                    work_date=target,
                    logged_to_timesheet=False,
                )
            )

        await session.flush()

        # Recompute hours_worked_total from the source of truth (all sessions).
        total_stmt = select(func.coalesce(func.sum(CompletedTask.hours_worked), 0.0)).where(
            and_(
                CompletedTask.user_id == user_id,
                CompletedTask.todo_task_id == task.id,
            )
        )
        task.hours_worked_total = float((await session.execute(total_stmt)).scalar() or 0.0)

        # Completion: attending a meeting completes that scheduled event;
        # otherwise only when the user explicitly finished it.
        completed_now = bool(mark_completed or is_meeting)
        if completed_now and task.status == "active":
            task.status = "completed"
            task.completed_at = datetime.utcnow()
        task.updated_at = datetime.utcnow()

        await session.commit()

        return {
            "title": task.title,
            "hours": hours,
            "created_task": created_task,
            "completed": completed_now,
            "is_meeting": is_meeting,
        }


async def _log_completed_work(user_id, target) -> dict:
    from datetime import datetime
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.completed_task import CompletedTask
    from app.services.timesheet_service import TimesheetService
    from app.services.audit_service import AuditService
    from app.schemas.timesheet import TimesheetCreate

    async with get_async_session() as session:
        stmt = select(CompletedTask).where(
            and_(
                CompletedTask.user_id == user_id,
                CompletedTask.work_date == target,
                CompletedTask.logged_to_timesheet == False,  # noqa: E712
            )
        )
        result = await session.execute(stmt)
        tasks = list(result.scalars().all())

        if not tasks:
            return {"nothing_to_log": True}

        timesheet_service = TimesheetService(db=session)
        audit_service = AuditService(db=session)
        logged = []
        failed = []
        total_hours = 0.0

        for ct in tasks:
            hours = min(max(ct.hours_worked or 0.25, 0.25), 24.0)
            description = (ct.title or "Activity")[:500]
            # jira_ref may be None now (column is nullable) — pass None.
            jira_ref = ct.jira_ref or None
            source = "jira" if jira_ref else "user_input"
            try:
                entry = TimesheetCreate(
                    entry_date=target,
                    jira_ref=jira_ref,
                    description=description,
                    hours=hours,
                    source=source,
                )
                ts_entry = await timesheet_service.create_entry(
                    user_id=user_id, entry=entry
                )
                # TimesheetService.create_entry does not write an audit log —
                # record one here for the 'create' action.
                await audit_service.log_action(
                    actor_id=user_id,
                    action="create",
                    entry_id=ts_entry.id,
                    details={
                        "new_values": {
                            "entry_date": target.isoformat(),
                            "jira_ref": jira_ref,
                            "description": description,
                            "hours": hours,
                            "source": source,
                        }
                    },
                )
                ct.logged_to_timesheet = True
                ct.updated_at = datetime.utcnow()
                logged.append({"title": ct.title, "hours": hours})
                total_hours += hours
            except Exception as e:  # noqa: BLE001
                logger.error("Failed to log completed work '%s': %s", ct.title, e)
                failed.append({"title": ct.title, "error": str(e)})

        await session.commit()
        return {"logged": logged, "failed": failed, "total_hours": total_hours}
