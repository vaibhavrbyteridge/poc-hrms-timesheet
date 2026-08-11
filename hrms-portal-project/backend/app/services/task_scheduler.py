"""Task Scheduler — hourly sync of todo_tasks for active users.

Tracks which users have been active (chatted) and syncs their tasks
from external sources every hour.
"""

import asyncio
import logging
from uuid import UUID

logger = logging.getLogger("app.services.task_scheduler")

# Set of user IDs that have chatted today — synced hourly
_active_users: set[UUID] = set()
_scheduler_task: asyncio.Task | None = None
_SYNC_INTERVAL_SECONDS = 3600  # 1 hour


def mark_user_active(user_id: UUID):
    """Mark a user as active (they initiated a chat). Will be synced hourly."""
    _active_users.add(user_id)
    logger.debug("Marked user %s as active for hourly sync", user_id)


def get_active_users() -> set[UUID]:
    """Get the set of currently active user IDs."""
    return _active_users.copy()


async def _hourly_sync_loop():
    """Background loop that syncs tasks for all active users every hour."""
    while True:
        await asyncio.sleep(_SYNC_INTERVAL_SECONDS)
        if not _active_users:
            logger.debug("Hourly sync: no active users, skipping")
            continue

        logger.info("Hourly sync: syncing %d active users", len(_active_users))

        for user_id in _active_users.copy():
            try:
                from app.database.engine import get_async_session
                from app.services.task_sync_service import TaskSyncService

                async with get_async_session() as session:
                    sync_service = TaskSyncService(session)
                    result = await sync_service.sync_user_tasks(user_id)
                    logger.info(
                        "Hourly sync: user=%s — %d new, %d updated",
                        user_id,
                        result.get("new", 0),
                        result.get("updated", 0),
                    )
            except Exception as e:
                logger.error("Hourly sync failed for user=%s: %s", user_id, e)


async def start_task_scheduler():
    """Start the hourly task sync background loop."""
    global _scheduler_task
    _scheduler_task = asyncio.create_task(_hourly_sync_loop())
    logger.info("Task scheduler started (interval: %ds)", _SYNC_INTERVAL_SECONDS)


async def stop_task_scheduler():
    """Stop the hourly task sync background loop."""
    global _scheduler_task
    if _scheduler_task:
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
        _scheduler_task = None
    logger.info("Task scheduler stopped")
