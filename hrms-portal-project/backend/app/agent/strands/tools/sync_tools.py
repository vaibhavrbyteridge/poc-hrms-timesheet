"""Sync Strands tools.

Let the user trigger a fresh data-source sync from chat ("sync my jira",
"sync my emails", "sync my calendar"). These wrap SyncService and return a
short summary string.
"""

import logging

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.sync")


@tool
def sync_jira() -> str:
    """Sync the user's Jira tickets into their task list.

    Execute immediately when the user asks to sync Jira ("sync my jira",
    "refresh jira"). No confirmation needed.

    Returns:
        A summary of how many Jira tasks were fetched/created/updated.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    logger.info("sync_jira tool called for user=%s", user_id)
    try:
        result = run_async(_run_sync("jira", user_id))
        return _format_summary("Jira", result)
    except Exception as e:  # noqa: BLE001
        logger.error("sync_jira tool failed: %s", e, exc_info=True)
        return f"❌ Failed to sync Jira: {str(e)}"


@tool
def sync_outlook() -> str:
    """Sync the user's Outlook emails into the app.

    Execute immediately when the user asks to sync email ("sync my emails",
    "refresh outlook"). No confirmation needed.

    Returns:
        A summary of how many emails were fetched/created/updated, or a note
        that Microsoft is not connected.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    logger.info("sync_outlook tool called for user=%s", user_id)
    try:
        result = run_async(_run_sync("outlook", user_id))
        if result.get("status") == "error":
            return f"⚠️ Could not sync emails: {result.get('error', 'unknown error')}"
        return _format_summary("Outlook emails", result)
    except Exception as e:  # noqa: BLE001
        logger.error("sync_outlook tool failed: %s", e, exc_info=True)
        return f"❌ Failed to sync Outlook: {str(e)}"


@tool
def sync_calendar() -> str:
    """Sync the user's Calendar & Teams meetings into their task list.

    Execute immediately when the user asks to sync calendar/meetings. No
    confirmation needed.

    Returns:
        A summary of how many calendar/Teams items were fetched/created/updated.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    logger.info("sync_calendar tool called for user=%s", user_id)
    try:
        result = run_async(_run_sync("calendar", user_id))
        return _format_summary("Calendar & Teams", result)
    except Exception as e:  # noqa: BLE001
        logger.error("sync_calendar tool failed: %s", e, exc_info=True)
        return f"❌ Failed to sync calendar: {str(e)}"


def _format_summary(label: str, result: dict) -> str:
    if result.get("status") == "error":
        return f"⚠️ {label} sync failed: {result.get('error', 'unknown error')}"
    fetched = result.get("fetched", 0)
    created = result.get("created", 0)
    updated = result.get("updated", 0)
    return (
        f"✅ {label} synced:\n"
        f"• Fetched: {fetched}\n"
        f"• New: {created}\n"
        f"• Updated: {updated}"
    )


# Internal async helper


async def _run_sync(source: str, user_id) -> dict:
    from app.database.engine import get_async_session
    from app.services.sync_service import SyncService

    async with get_async_session() as session:
        service = SyncService(session)
        if source == "jira":
            result = await service.sync_jira(user_id)
        elif source == "outlook":
            result = await service.sync_outlook(user_id)
        else:
            result = await service.sync_calendar(user_id)
        await session.commit()
        return result
