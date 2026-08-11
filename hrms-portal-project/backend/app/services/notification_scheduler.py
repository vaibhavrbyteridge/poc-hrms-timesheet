"""Background notification scheduler using APScheduler.

Runs alongside FastAPI and triggers notification checks:
- Daily at 17:00 for each user: check for missing timesheet entries (Req 11.1)
- Periodic check for post-meeting suggestions (Req 11.2)

The scheduler is started on application startup and shut down gracefully
on application shutdown.
"""

import logging
from datetime import date, datetime, timedelta
from uuid import UUID

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger("app.services.notification_scheduler")

# Singleton scheduler instance
_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    """Get or create the singleton APScheduler instance.

    Returns:
        The AsyncIOScheduler instance.
    """
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(
            job_defaults={
                "coalesce": True,  # Combine missed executions into one
                "max_instances": 1,  # Only one instance of each job at a time
                "misfire_grace_time": 300,  # 5 min grace period for misfires
            }
        )
    return _scheduler


async def start_notification_scheduler() -> None:
    """Start the background notification scheduler.

    Registers jobs:
    1. Daily 17:00 check for missing timesheet entries (Req 11.1)
    2. Every 10 minutes: check for post-meeting suggestions (Req 11.2)

    Should be called during FastAPI application startup.
    """
    scheduler = get_scheduler()

    # Job 1: Daily 17:00 reminder check (Req 11.1)
    scheduler.add_job(
        _run_daily_reminder_check,
        trigger=CronTrigger(hour=17, minute=0, day_of_week="mon-fri"),
        id="daily_reminder_check",
        name="Daily 17:00 Timesheet Reminder Check",
        replace_existing=True,
    )

    # Job 2: Post-meeting suggestion check every 10 minutes (Req 11.2)
    scheduler.add_job(
        _run_post_meeting_check,
        trigger=IntervalTrigger(minutes=10),
        id="post_meeting_check",
        name="Post-Meeting Suggestion Check",
        replace_existing=True,
    )

    scheduler.start()
    logger.info("Notification scheduler started with %d jobs", len(scheduler.get_jobs()))


async def stop_notification_scheduler() -> None:
    """Shut down the background notification scheduler gracefully.

    Should be called during FastAPI application shutdown.
    """
    scheduler = get_scheduler()
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Notification scheduler shut down")


async def _run_daily_reminder_check() -> None:
    """Execute the daily 17:00 reminder check for all active users.

    Retrieves all users and calls check_and_notify for each one.
    Runs within the scheduler's event loop.

    Requirements: 11.1
    """
    logger.info("Running daily reminder check at 17:00")

    try:
        from app.config import get_settings
        from app.database.engine import get_async_session
        from app.services.notification_service import NotificationService

        settings = get_settings()

        async with get_async_session() as db:
            from app.models.user import User
            from sqlalchemy import select

            # Get all active users
            result = await db.execute(select(User.id))
            user_ids = [row[0] for row in result.fetchall()]

            notification_service = NotificationService(
                settings=settings,
                db=db,
            )

            for user_id in user_ids:
                try:
                    await notification_service.check_and_notify(user_id)
                except Exception as e:
                    logger.error(
                        "Error checking notifications for user=%s: %s",
                        user_id,
                        e,
                    )

            await db.commit()

    except Exception as e:
        logger.error("Daily reminder check failed: %s", e, exc_info=True)


async def _run_post_meeting_check() -> None:
    """Execute the post-meeting suggestion check for all active users."""
    logger.info("Running post-meeting suggestion check")

    try:
        from app.config import get_settings
        from app.database.engine import get_async_session
        from app.services.calendar_service import CalendarService
        from app.services.notification_service import NotificationService

        settings = get_settings()

        async with get_async_session() as db:
            from app.models.user import User
            from sqlalchemy import select

            result = await db.execute(select(User.id))
            user_ids = [row[0] for row in result.fetchall()]

            today = date.today()

            calendar_service = CalendarService(settings=settings)
            notification_service = NotificationService(settings=settings, db=db)

            for user_id in user_ids:
                try:
                    events = await calendar_service.get_events(user_id, today, today)
                    event_dicts = []
                    for event in events:
                        duration_minutes = (
                            event.end_time - event.start_time
                        ).total_seconds() / 60
                        event_dicts.append({
                            "name": event.name,
                            "start_time": event.start_time,
                            "end_time": event.end_time,
                            "duration_minutes": duration_minutes,
                        })
                    await notification_service.check_post_meeting_suggestions(user_id, event_dicts)
                except Exception as e:
                    logger.debug("Skipping post-meeting check for user=%s: %s", user_id, e)

            await db.commit()

    except Exception as e:
        logger.error("Post-meeting check failed: %s", e, exc_info=True)
