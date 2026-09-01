"""Focused tests for the daily work-state logic (no LLM, no external APIs).

Uses an isolated in-memory SQLite DB with the real models to prove:
- pending vs worked-not-finished vs finished
- meeting attendance is deduplicated (never counted/listed twice)
- utilisation is computed once from completed_tasks
- completed tasks drop out of pending
- logging to timesheet is idempotent

These drive the canonical write path (_record_work) and DailyStateService
directly, which is where the state logic lives.
"""

import uuid
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database.base import Base
from app.models.user import User
from app.models.todo_task import ToDoTask
from app.models.completed_task import CompletedTask
from app.services.daily_state_service import DailyStateService

TODAY = date.today()


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


@pytest_asyncio.fixture
async def user(session):
    u = User(
        id=uuid.uuid4(),
        email="t@example.com",
        name="Tester",
        employee_id="E1",
        password_hash="x",
        role="user",
    )
    session.add(u)
    await session.commit()
    return u


async def _add_task(session, user, *, title, source="jira", ext=None, jira_ref=None,
                    category="development", est=None):
    t = ToDoTask(
        user_id=user.id,
        source=source,
        external_id=ext or f"{source}-{uuid.uuid4().hex[:6]}",
        title=title,
        jira_ref=jira_ref,
        estimated_hours=est,
        status="active",
        task_type="do_today",
        category=category,
        confidence="high",
        fetched_at=__import__("datetime").datetime.utcnow(),
    )
    session.add(t)
    await session.commit()
    return t


async def _record(session_factory_user, **kwargs):
    """Call the canonical write path with its own session (as tools do)."""
    from app.agent.strands.tools import work_tools
    return await work_tools._record_work(**kwargs)


@pytest.mark.asyncio
async def test_pending_tasks_show(session, user, monkeypatch):
    await _add_task(session, user, title="Req screen", jira_ref="SCRUM-111", est=2)
    await _add_task(session, user, title="Engine", jira_ref="CMTT-1")
    await _add_task(session, user, title="HRMS task2", jira_ref="SCRUM-112")

    summary = await DailyStateService(session).get_summary(user.id, TODAY)
    assert len(summary["pending_tasks"]) == 3
    assert summary["worked_hours"] == 0
    assert summary["completed_work"] == []


@pytest.mark.asyncio
async def test_worked_not_finished_stays_pending(session, user):
    t = await _add_task(session, user, title="Engine", jira_ref="CMTT-1")

    # Record 3h WITHOUT completing.
    from app.agent.strands.tools import work_tools
    # Patch get_async_session used inside _record_work to reuse THIS session.
    import app.database.engine as eng

    class _Ctx:
        async def __aenter__(self):
            return session
        async def __aexit__(self, *a):
            return False

    # _record_work uses get_async_session(); make it yield our test session.
    import contextlib

    @contextlib.asynccontextmanager
    async def fake_session():
        yield session

    import app.agent.strands.tools.work_tools as wt
    # _record_work imports get_async_session locally from app.database.engine
    orig = eng.get_async_session
    eng.get_async_session = fake_session
    # Also patch _find_task_by_identifier's session usage path via task_tools
    try:
        res = await wt._record_work(
            user_id=user.id, target=TODAY,
            task_identifier="CMTT-1", title=None, hours=3.0,
            category=None, jira_ref="CMTT-1", mark_completed=False,
        )
    finally:
        eng.get_async_session = orig

    assert res["completed"] is False
    await session.refresh(t)
    assert t.status == "active"  # still pending

    summary = await DailyStateService(session).get_summary(user.id, TODAY)
    # Worked task is NOT in pending (shown as completed work instead), 3h counted.
    assert summary["worked_hours"] == 3.0
    titles = [c["jira_ref"] for c in summary["completed_work"]]
    assert "CMTT-1" in titles
    pending_refs = [p["jira_ref"] for p in summary["pending_tasks"]]
    assert "CMTT-1" not in pending_refs


@pytest.mark.asyncio
async def test_finished_marks_completed_and_utilisation(session, user):
    await _add_task(session, user, title="Engine", jira_ref="CMTT-1")
    await _add_task(session, user, title="HRMS", jira_ref="SCRUM-112")
    await _add_task(session, user, title="Req", jira_ref="SCRUM-111", est=2)
    # A meeting.
    await _add_task(session, user, title="AI POCs DSM", source="calendar",
                    category="meeting", est=0.5)

    import contextlib
    import app.database.engine as eng
    import app.agent.strands.tools.work_tools as wt

    @contextlib.asynccontextmanager
    async def fake_session():
        yield session

    orig = eng.get_async_session
    eng.get_async_session = fake_session
    try:
        await wt._record_work(user_id=user.id, target=TODAY,
                              task_identifier="CMTT-1", title=None, hours=3.0,
                              category=None, jira_ref="CMTT-1", mark_completed=True)
        await wt._record_work(user_id=user.id, target=TODAY,
                              task_identifier="SCRUM-112", title=None, hours=3.0,
                              category=None, jira_ref="SCRUM-112", mark_completed=True)
        # Attend the meeting TWICE — must NOT double count.
        await wt._record_work(user_id=user.id, target=TODAY,
                              task_identifier="AI POCs DSM", title=None, hours=0.5,
                              category="meeting", jira_ref=None, mark_completed=False)
        await wt._record_work(user_id=user.id, target=TODAY,
                              task_identifier="AI POCs DSM", title=None, hours=0.5,
                              category="meeting", jira_ref=None, mark_completed=False)
    finally:
        eng.get_async_session = orig

    summary = await DailyStateService(session).get_summary(user.id, TODAY)

    # CMTT-1 + SCRUM-112 completed (3+3), meeting attended once (0.5) = 6.5h
    assert summary["worked_hours"] == 6.5
    # Service rounds utilisation to 1 decimal (6.5/8 = 81.25 → 81.2/81.3).
    assert summary["utilisation_percent"] == pytest.approx(81.25, abs=0.1)
    assert summary["remaining_hours"] == pytest.approx(1.5, abs=0.01)

    # Completed tasks are NOT pending.
    pending_refs = [p["jira_ref"] for p in summary["pending_tasks"]]
    assert "CMTT-1" not in pending_refs
    assert "SCRUM-112" not in pending_refs
    assert "SCRUM-111" in pending_refs  # untouched → still pending

    # Meeting appears exactly once as attended, and not in pending meetings.
    assert len(summary["attended_meetings"]) == 1
    assert len(summary["pending_meetings"]) == 0


@pytest.mark.asyncio
async def test_completed_count_matches(session, user):
    await _add_task(session, user, title="Engine", jira_ref="CMTT-1")
    import contextlib
    import app.database.engine as eng
    import app.agent.strands.tools.work_tools as wt

    @contextlib.asynccontextmanager
    async def fake_session():
        yield session

    orig = eng.get_async_session
    eng.get_async_session = fake_session
    try:
        # Re-stating hours must not create a second session or inflate hours.
        await wt._record_work(user_id=user.id, target=TODAY, task_identifier="CMTT-1",
                              title=None, hours=2.0, category=None, jira_ref="CMTT-1",
                              mark_completed=False)
        await wt._record_work(user_id=user.id, target=TODAY, task_identifier="CMTT-1",
                              title=None, hours=3.0, category=None, jira_ref="CMTT-1",
                              mark_completed=False)
    finally:
        eng.get_async_session = orig

    summary = await DailyStateService(session).get_summary(user.id, TODAY)
    # One session, latest hours = 3 (not 2+3=5).
    assert summary["worked_hours"] == 3.0
    assert len(summary["completed_work"]) == 1
