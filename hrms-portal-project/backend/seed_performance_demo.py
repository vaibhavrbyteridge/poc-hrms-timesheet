"""Seed realistic demo data so the Performance screen has output to show.

Populates, for the demo user (vaibhavr@byteridge.com), relative to TODAY:
- timesheet_entries across the current month + current week (varied hours,
  valid sources: jira / user_input / teams_call / calendar / kpi_kra)
- todo_tasks (Jira-sourced, mix of active/completed) → Jira progress
- completed_tasks (today) → "work done today"
- a KPI quarter + KPI definitions + some completions for the current quarter

Idempotent-ish: clears this user's current-month timesheets, jira todo_tasks,
today's completed_tasks, and the active KPI quarter it created, then re-seeds.

Run:  python seed_performance_demo.py
Requires the demo user to exist (run seed_user.py first).
"""

import asyncio
import calendar as _calendar
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

DEMO_EMAIL = "vaibhavr@byteridge.com"

# Valid timesheet source enum values (backend): jira | kpi_kra | user_input | teams_call | calendar
# A realistic daily mix (jira_ref, description, hours, source, status)
def _work_day(d: date, entries):
    return {"entry_date": d, "entries": entries}


def _recent_weekdays(today: date, count: int = 20):
    """The last `count` weekdays (Mon-Fri) ending at today (inclusive).

    Uses a trailing window rather than only the current month so the demo has a
    full current week AND some history — the monthly dashboard still sums only
    from the 1st, but the daily-hours/weekly charts are populated meaningfully
    even early in a month.
    """
    days = []
    cur = today
    while len(days) < count:
        if cur.weekday() < 5:
            days.append(cur)
        cur -= timedelta(days=1)
    return sorted(days)


def _build_timesheets(today: date):
    """Build varied entries for the last ~20 weekdays up to today."""
    weekdays = _recent_weekdays(today, 20)
    # Rotating day templates to create variety (some 8h, some under, some over).
    templates = [
        # ~8h balanced
        [
            ("SCRUM-112", "Worked on timesheet API endpoints", Decimal("4.0"), "jira", "submitted"),
            ("SCRUM-111", "Requirement screen UI", Decimal("2.5"), "jira", "submitted"),
            (None, "Daily standup", Decimal("0.5"), "teams_call", "submitted"),
            (None, "Sprint sync meeting", Decimal("1.0"), "calendar", "submitted"),
        ],
        # ~7h (slightly under)
        [
            ("CMTT-1", "Position calculation engine", Decimal("3.5"), "jira", "approved"),
            ("SCRUM-110", "Code review + fixes", Decimal("2.0"), "jira", "approved"),
            (None, "1:1 with manager", Decimal("0.5"), "calendar", "approved"),
            (None, "KPI: improve test coverage", Decimal("1.0"), "kpi_kra", "approved"),
        ],
        # ~9h (slightly over)
        [
            ("SCRUM-113", "Auth hotfix + monitoring", Decimal("5.0"), "jira", "approved"),
            ("CMTT-2", "Trading desk integration", Decimal("2.5"), "jira", "approved"),
            (None, "Architecture discussion", Decimal("1.0"), "teams_call", "approved"),
            (None, "Documentation", Decimal("0.5"), "user_input", "approved"),
        ],
        # ~6h (under)
        [
            ("SCRUM-114", "Unit tests for timesheet CRUD", Decimal("3.0"), "jira", "submitted"),
            (None, "Team retro", Decimal("1.0"), "calendar", "submitted"),
            ("SCRUM-109", "Bug triage", Decimal("2.0"), "jira", "submitted"),
        ],
        # ~8h dev-heavy
        [
            ("CMTT-1", "Position engine — real-time feed", Decimal("6.0"), "jira", "draft"),
            (None, "Standup", Decimal("0.5"), "teams_call", "draft"),
            (None, "KPI: documentation", Decimal("1.5"), "kpi_kra", "draft"),
        ],
    ]
    days = []
    for i, d in enumerate(weekdays):
        tpl = templates[i % len(templates)]
        entries = [
            {"jira_ref": jr, "description": desc, "hours": hrs, "source": src, "status": st}
            for (jr, desc, hrs, src, st) in tpl
        ]
        days.append(_work_day(d, entries))
    return days


def _quarter_bounds(today: date):
    q = (today.month - 1) // 3 + 1
    start_month = 3 * (q - 1) + 1
    end_month = start_month + 2
    start = date(today.year, start_month, 1)
    last_day = _calendar.monthrange(today.year, end_month)[1]
    end = date(today.year, end_month, last_day)
    return q, start, end


async def seed():
    from app.database.engine import get_engine, verify_db_connection
    from app.models.timesheet import TimesheetEntry
    from app.models.todo_task import ToDoTask
    from app.models.completed_task import CompletedTask
    from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion
    from app.models.user import User
    from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
    from sqlalchemy import select, delete, and_

    await verify_db_connection()
    engine = get_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    today = date.today()
    month_start = today.replace(day=1)

    async with session_factory() as session:
        result = await session.execute(select(User).where(User.email == DEMO_EMAIL))
        user = result.scalar_one_or_none()
        if not user:
            print(f"Error: user {DEMO_EMAIL} not found. Run seed_user.py first.")
            return
        print(f"Seeding performance demo data for {user.name} ({user.email})")
        print(f"Today = {today.isoformat()}  Month start = {month_start.isoformat()}")

        # ---------------- Timesheets (trailing ~20 weekdays up to today) --------
        ts_days = _build_timesheets(today)
        earliest = ts_days[0]["entry_date"] if ts_days else month_start
        await session.execute(
            delete(TimesheetEntry).where(
                and_(
                    TimesheetEntry.user_id == user.id,
                    TimesheetEntry.entry_date >= earliest,
                    TimesheetEntry.entry_date <= today,
                )
            )
        )
        ts_count = 0
        total_hours = Decimal("0.0")
        for day in ts_days:
            for e in day["entries"]:
                session.add(
                    TimesheetEntry(
                        id=uuid.uuid4(),
                        user_id=user.id,
                        entry_date=day["entry_date"],
                        jira_ref=e["jira_ref"],
                        description=e["description"],
                        hours=e["hours"],
                        source=e["source"],
                        status=e["status"],
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                )
                ts_count += 1
                total_hours += e["hours"]
        print(f"  timesheet_entries: {ts_count} entries, {total_hours}h across {len(ts_days)} weekdays")

        # ---------------- Jira todo_tasks (drives Jira progress) ----------------
        # Delete completed_tasks FIRST (FK: completed_tasks.todo_task_id -> todo_tasks.id),
        # then the jira todo_tasks, to avoid FK violations on re-run.
        await session.execute(
            delete(CompletedTask).where(CompletedTask.user_id == user.id)
        )
        await session.execute(
            delete(ToDoTask).where(
                and_(ToDoTask.user_id == user.id, ToDoTask.source == "jira")
            )
        )
        jira_tasks = [
            ("SCRUM-109", "Bug triage for auth service", "completed", 3.0, 3.0),
            ("SCRUM-110", "Code review + fixes", "completed", 2.0, 2.0),
            ("CMTT-2", "Trading desk integration", "completed", 5.0, 5.0),
            ("SCRUM-112", "Timesheet API endpoints", "active", 4.0, None),
            ("SCRUM-111", "Requirement screen UI", "active", 2.0, None),
            ("CMTT-1", "Real-time position calculation engine", "active", 8.0, None),
        ]
        task_ids: dict[str, uuid.UUID] = {}
        for tid, summary, status, sp, actual in jira_tasks:
            task = ToDoTask(
                user_id=user.id,
                source="jira",
                external_id=tid,
                title=f"[{tid}] {summary}",
                description=summary,
                project_name="SCRUM Sprint 1" if tid.startswith("SCRUM") else "CMTT Sprint 1",
                jira_ref=tid,
                estimated_hours=sp,
                actual_hours=actual,
                status=status,
                task_type="do_today",
                story_points=sp,
                category="development",
                confidence="high",
                fetched_at=datetime.utcnow(),
                completed_at=datetime.utcnow() if status == "completed" else None,
            )
            session.add(task)
            await session.flush()  # assign task.id
            task_ids[tid] = task.id
        print(f"  todo_tasks (jira): {len(jira_tasks)} (3 completed, 3 active)")

        # ---------------- completed_tasks for TODAY (work done today) ----------------
        # completed_tasks.todo_task_id has a FK to todo_tasks — link to real rows.
        # (Existing completed_tasks were already cleared above.)
        todays_work = [
            ("CMTT-1", "Real-time position calculation engine", "development", 3.0),
            ("SCRUM-112", "Timesheet API endpoints", "development", 3.0),
        ]
        for jr, title, cat, hrs in todays_work:
            session.add(
                CompletedTask(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    todo_task_id=task_ids[jr],
                    title=title,
                    jira_ref=jr,
                    category=cat,
                    hours_worked=hrs,
                    work_date=today,
                    logged_to_timesheet=False,
                )
            )
        print(f"  completed_tasks (today): {len(todays_work)}")

        # ---------------- KPI quarter + definitions + completions ----------------
        q, q_start, q_end = _quarter_bounds(today)
        # Remove any quarter this seed previously created for this user. Bulk
        # DELETE does NOT trigger ORM cascade, so delete children explicitly:
        # completions -> definitions -> quarter.
        prev_q = (
            await session.execute(
                select(KPIQuarter.id).where(
                    and_(
                        KPIQuarter.created_by == user.id,
                        KPIQuarter.name == f"Q{q} {today.year}",
                    )
                )
            )
        ).scalars().all()
        if prev_q:
            prev_defs = (
                await session.execute(
                    select(KPIDefinition.id).where(KPIDefinition.quarter_id.in_(prev_q))
                )
            ).scalars().all()
            if prev_defs:
                await session.execute(
                    delete(KPICompletion).where(KPICompletion.kpi_id.in_(prev_defs))
                )
                await session.execute(
                    delete(KPIDefinition).where(KPIDefinition.id.in_(prev_defs))
                )
            await session.execute(delete(KPIQuarter).where(KPIQuarter.id.in_(prev_q)))
        from sqlalchemy import update as _update
        await session.execute(_update(KPIQuarter).where(KPIQuarter.is_active == True).values(is_active=False))  # noqa: E712

        quarter = KPIQuarter(
            id=uuid.uuid4(),
            name=f"Q{q} {today.year}",
            year=today.year,
            quarter=q,
            start_date=q_start,
            end_date=q_end,
            mandatory_count=3,
            is_active=True,
            created_by=user.id,
            created_at=datetime.utcnow(),
        )
        session.add(quarter)
        await session.flush()

        kpis = [
            ("Ship the Timesheet AI POC", "Deliver a working end-to-end demo.", True, True),
            ("Achieve 80% unit test coverage", "Raise backend coverage to 80%.", True, False),
            ("Complete AWS SAA certification", "Pass the exam this quarter.", True, False),
            ("Improve chat response quality", "Refine assistant prompts.", False, True),
            ("Write internal documentation", "Document agent architecture.", False, False),
        ]
        completed_n = 0
        for idx, (title, desc, mandatory, done) in enumerate(kpis):
            kpi = KPIDefinition(
                id=uuid.uuid4(),
                quarter_id=quarter.id,
                title=title,
                description=desc,
                is_mandatory=mandatory,
                order_index=idx,
                created_at=datetime.utcnow(),
            )
            session.add(kpi)
            await session.flush()
            session.add(
                KPICompletion(
                    id=uuid.uuid4(),
                    kpi_id=kpi.id,
                    user_id=user.id,
                    is_completed=done,
                    completion_note="Done" if done else None,
                    completed_at=datetime.utcnow() if done else None,
                    created_at=datetime.utcnow(),
                )
            )
            if done:
                completed_n += 1
        print(f"  KPI quarter {quarter.name}: {len(kpis)} KPIs ({completed_n} completed)")

        await session.commit()
        print("\n[OK] Performance demo data seeded for the CURRENT month, week and quarter.")
        print("     Open /performance and try both Weekly and Monthly views.")


if __name__ == "__main__":
    asyncio.run(seed())
