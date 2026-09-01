"""Sync router — trigger data-source syncs and read sync status.

Endpoints:
- POST /api/sync/jira      → sync Jira tickets into todo_tasks
- POST /api/sync/outlook   → sync Outlook emails into outlook_emails (weekly opt)
- POST /api/sync/calendar  → sync Calendar + Teams meetings into todo_tasks
- GET  /api/sync/status    → latest SyncRun per source for the user

All endpoints are scoped to the authenticated user from request.state.user_id.
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import func

from app.database.engine import get_db_session
from app.models.sync_run import SyncRun
from app.models.todo_task import ToDoTask
from app.services.sync_service import SyncService

logger = logging.getLogger("app.routers.sync")

router = APIRouter(prefix="/api/sync", tags=["sync"])


def _current_user_id(request: Request) -> UUID:
    """Extract the authenticated user id from request state (401 if missing)."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UUID(user_id)


@router.post("/jira")
async def sync_jira(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Sync Jira tickets for the authenticated user."""
    user_id = _current_user_id(request)
    return await SyncService(db).sync_jira(user_id)


@router.post("/outlook")
async def sync_outlook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    weekly: bool = False,
) -> dict:
    """Sync Outlook emails for the authenticated user (weekly=last 7 days)."""
    user_id = _current_user_id(request)
    return await SyncService(db).sync_outlook(user_id, weekly=weekly)


@router.post("/calendar")
async def sync_calendar(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Sync Calendar + Teams meetings for the authenticated user."""
    user_id = _current_user_id(request)
    return await SyncService(db).sync_calendar(user_id)


@router.post("/all")
async def sync_all(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Run all data-source syncs (Jira, Calendar/Teams, Outlook) in one shot."""
    user_id = _current_user_id(request)
    return await SyncService(db).sync_all(user_id)


@router.get("/status")
async def sync_status(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict:
    """Return the most recent SyncRun per source plus a live active-task count."""
    user_id = _current_user_id(request)

    stmt = (
        select(SyncRun)
        .where(SyncRun.user_id == user_id)
        .order_by(SyncRun.started_at.desc())
    )
    result = await db.execute(stmt)
    runs = result.scalars().all()

    latest: dict = {"jira": None, "outlook": None, "calendar": None}
    for run in runs:
        if run.source in latest and latest[run.source] is None:
            latest[run.source] = run.to_dict()

    # Live count of the user's active todo_tasks (reflects DB state after syncs).
    count_stmt = (
        select(func.count())
        .select_from(ToDoTask)
        .where(ToDoTask.user_id == user_id, ToDoTask.status == "active")
    )
    count_result = await db.execute(count_stmt)
    latest["todo_active_count"] = count_result.scalar() or 0

    return latest
