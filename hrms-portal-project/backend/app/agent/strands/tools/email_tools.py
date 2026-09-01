"""Email-related Strands tools.

Read-only tools that surface the user's synced Outlook emails from the
outlook_emails table. They NEVER hit Microsoft Graph directly — emails must be
synced first via the Data Sources page ("Sync Emails") or the sync tools.
"""

import logging
from datetime import date, datetime, timedelta

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.email")


@tool
def get_today_emails() -> str:
    """Get the user's Outlook emails received today.

    Use this tool when the user asks about:
    - Their emails today
    - Any new/unread mail
    - Who emailed them

    Returns:
        A formatted list of today's emails (sender, subject, importance,
        read/unread). Reads from synced data only.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date

    logger.info("get_today_emails called for user=%s", user_id)

    try:
        emails = run_async(_fetch_emails(user_id, target, target))
        if not emails:
            return (
                "No emails found for today. Go to **Data Sources** and click "
                "**Sync Emails** to pull your latest Outlook messages."
            )
        return _format_emails(emails, f"Today ({target.strftime('%A, %d %b %Y')})")
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to get today's emails: %s", e, exc_info=True)
        return f"Unable to retrieve emails: {str(e)}"


@tool
def get_week_emails() -> str:
    """Get the user's Outlook emails from the last 7 days.

    Use this tool when the user asks about:
    - Their emails this week
    - Recent mail
    - What came in over the past few days

    Returns:
        A formatted list of the last 7 days' emails. Reads from synced data only.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    end = ctx.target_date
    start = end - timedelta(days=7)

    logger.info("get_week_emails called for user=%s", user_id)

    try:
        emails = run_async(_fetch_emails(user_id, start, end))
        if not emails:
            return (
                "No emails found for the last 7 days. Go to **Data Sources** and "
                "click **Sync Emails** to pull your latest Outlook messages."
            )
        return _format_emails(
            emails, f"{start.strftime('%d %b')} – {end.strftime('%d %b %Y')}"
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Failed to get week's emails: %s", e, exc_info=True)
        return f"Unable to retrieve emails: {str(e)}"


def _format_emails(emails: list[dict], label: str) -> str:
    lines = [f"**📬 Emails — {label}** ({len(emails)})\n"]
    unread = 0
    for e in emails:
        subject = e.get("subject") or "(no subject)"
        sender = e.get("sender_name") or e.get("sender_email") or "Unknown"
        importance = (e.get("importance") or "normal").lower()
        is_read = e.get("is_read", False)
        if not is_read:
            unread += 1
        read_flag = "○ unread" if not is_read else "✓ read"
        imp_flag = " ⚠️ high" if importance == "high" else ""
        lines.append(f"  • **{subject}** — {sender} ({read_flag}{imp_flag})")
    lines.append("")
    lines.append(f"**{unread} unread** of {len(emails)}")
    return "\n".join(lines)


# Internal async helpers


async def _fetch_emails(user_id, start: date, end: date) -> list[dict]:
    """Fetch synced emails for a date range (inclusive) from outlook_emails."""
    from sqlalchemy import and_, select
    from app.database.engine import get_async_session
    from app.models.outlook_email import OutlookEmail

    start_dt = datetime.combine(start, datetime.min.time())
    end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())

    async with get_async_session() as session:
        stmt = (
            select(OutlookEmail)
            .where(
                and_(
                    OutlookEmail.user_id == user_id,
                    OutlookEmail.received_at >= start_dt,
                    OutlookEmail.received_at < end_dt,
                )
            )
            .order_by(OutlookEmail.received_at.desc())
            .limit(100)
        )
        result = await session.execute(stmt)
        emails = result.scalars().all()
        return [e.to_dict() for e in emails]
