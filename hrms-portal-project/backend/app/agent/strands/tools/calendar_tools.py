"""Calendar-related Strands tools.

Thin wrapper around CalendarService for retrieving Microsoft Calendar events.
"""

import logging
from datetime import date, timedelta
from typing import Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.calendar")


@tool
def get_calendar_events(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> str:
    """Retrieve calendar events from the user's Microsoft Calendar.

    Use this tool when the user asks about:
    - Their calendar or schedule
    - Meetings they attended or have
    - What's on their calendar for a specific day
    - Daily activities (as one of multiple sources)

    Args:
        start_date: Start date in YYYY-MM-DD format. Defaults to today.
        end_date: End date in YYYY-MM-DD format. Defaults to start_date (single day).

    Returns:
        A formatted string listing calendar events with name, time, duration,
        and attendees. Returns an error message if the Calendar API is unavailable.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    target = ctx.target_date
    
    # Parse dates or use defaults
    try:
        start = date.fromisoformat(start_date) if start_date else target
        end = date.fromisoformat(end_date) if end_date else start
    except ValueError as e:
        return f"Invalid date format. Please use YYYY-MM-DD. Error: {e}"
    
    # Validate date range (max 31 days)
    if (end - start).days > 31:
        return "Date range cannot exceed 31 days."
    
    logger.info(
        "get_calendar_events called for user=%s, range=%s to %s",
        user_id, start, end
    )
    
    try:
        events = run_async(
            _fetch_calendar_events(user_id, start, end)
        )
        
        if not events:
            return f"No calendar events found for {start.isoformat()}" + (
                f" to {end.isoformat()}" if end != start else ""
            ) + "."
        
        # Format events for the LLM
        lines = [f"Found {len(events)} calendar event(s):\n"]
        total_hours = 0.0
        
        for event in events:
            name = event.get("name", "Untitled Event")
            start_time = event.get("start_time", "")
            end_time = event.get("end_time", "")
            attendees = event.get("attendees", [])
            
            # Calculate duration
            duration_str = ""
            try:
                from datetime import datetime
                start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
                duration_hours = (end_dt - start_dt).total_seconds() / 3600
                duration_str = f" ({duration_hours:.2f}h)"
                total_hours += duration_hours
            except (ValueError, TypeError):
                pass
            
            # Format time
            time_str = ""
            if start_time:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                    time_str = dt.strftime("%H:%M")
                except (ValueError, TypeError):
                    time_str = start_time
            
            lines.append(f"• {name}{duration_str}")
            if time_str:
                lines.append(f"  Time: {time_str}")
            if attendees:
                attendee_count = len(attendees)
                lines.append(f"  Attendees: {attendee_count}")
        
        if total_hours > 0:
            lines.append(f"\nTotal meeting time: {total_hours:.2f}h")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to fetch calendar events: %s", e, exc_info=True)
        return f"Unable to retrieve calendar events: {str(e)}"


async def _fetch_calendar_events(user_id, start: date, end: date) -> list[dict]:
    """Internal async function to fetch calendar events via CalendarService."""
    from app.services.calendar_service import (
        CalendarService,
        CalendarApiError,
        CalendarOAuthError,
    )
    from app.config import get_settings
    
    try:
        settings = get_settings()
        calendar_service = CalendarService(settings=settings)
        events = await calendar_service.get_events(user_id=user_id, start=start, end=end)
        return [event.to_dict() for event in events]
    except CalendarOAuthError as e:
        logger.warning("Calendar OAuth error for user=%s: %s", user_id, e)
        raise RuntimeError(
            "Calendar authentication expired. Please re-authenticate with Microsoft."
        )
    except CalendarApiError as e:
        logger.warning("Calendar API error for user=%s: %s", user_id, e)
        raise
