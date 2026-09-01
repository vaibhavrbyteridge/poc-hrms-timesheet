"""Teams-related Strands tools.

Thin wrapper for retrieving Microsoft Teams meetings.
"""

import logging
from datetime import date
from typing import Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.teams")


@tool
def get_teams_meetings(target_date: Optional[str] = None) -> str:
    """Retrieve Teams meetings for the user.

    Use this tool when the user asks about:
    - Their Teams meetings
    - Video calls or online meetings
    - Teams activities
    - Daily activities (as one of multiple sources)

    Args:
        target_date: Date in YYYY-MM-DD format. Defaults to today.

    Returns:
        A formatted string listing Teams meetings with name, duration,
        and start time. Returns an error message if Teams data is unavailable.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    # Parse date or use default
    try:
        target = date.fromisoformat(target_date) if target_date else ctx.target_date
    except ValueError as e:
        return f"Invalid date format. Please use YYYY-MM-DD. Error: {e}"
    
    logger.info(
        "get_teams_meetings called for user=%s, date=%s",
        user_id, target
    )
    
    try:
        meetings = run_async(
            _fetch_teams_meetings(str(user_id), target.isoformat())
        )
        
        if not meetings:
            return f"No Teams meetings found for {target.isoformat()}."
        
        # Format meetings for the LLM
        lines = [f"Found {len(meetings)} Teams meeting(s):\n"]
        total_minutes = 0
        
        for meeting in meetings:
            name = (
                meeting.get("meeting_name") or 
                meeting.get("subject") or 
                meeting.get("name") or 
                "Teams Meeting"
            )
            duration_mins = meeting.get("duration_minutes", 0)
            start_time = meeting.get("start_time", "")
            
            duration_str = ""
            if duration_mins:
                hours = duration_mins / 60
                duration_str = f" ({hours:.2f}h)"
                total_minutes += duration_mins
            
            time_str = ""
            if start_time:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(start_time)
                    time_str = f" at {dt.strftime('%H:%M')}"
                except (ValueError, TypeError):
                    pass
            
            lines.append(f"• {name}{duration_str}{time_str}")
        
        if total_minutes > 0:
            total_hours = total_minutes / 60
            lines.append(f"\nTotal Teams meeting time: {total_hours:.2f}h")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to fetch Teams meetings: %s", e, exc_info=True)
        return f"Unable to retrieve Teams meetings: {str(e)}"


async def _fetch_teams_meetings(user_id: str, target_date: str) -> list[dict]:
    """Fetch Teams meetings from the user's REAL Microsoft 365 calendar.

    Teams meetings are detected as online meetings on the calendar (isOnlineMeeting
    / onlineMeeting from Microsoft Graph). This replaces the previous mock Teams
    data path while preserving the shape expected by the formatter above:
    each dict has meeting_name, duration_minutes, and start_time.
    """
    from datetime import date as date_type
    from uuid import UUID

    try:
        from app.services.calendar_service import CalendarService
        from app.config import get_settings

        settings = get_settings()
        calendar_service = CalendarService(settings=settings)
        target = date_type.fromisoformat(target_date)
        events = await calendar_service.get_events(
            user_id=UUID(str(user_id)), start=target, end=target
        )

        meetings: list[dict] = []
        for event in events:
            e = event.to_dict() if hasattr(event, "to_dict") else event
            if not e.get("is_online_meeting"):
                continue

            duration_minutes = 0
            start_str = e.get("start_time", "")
            end_str = e.get("end_time", "")
            try:
                from datetime import datetime as _dt

                if start_str and end_str:
                    start_dt = _dt.fromisoformat(start_str)
                    end_dt = _dt.fromisoformat(end_str)
                    duration_minutes = int((end_dt - start_dt).total_seconds() / 60)
            except (ValueError, TypeError):
                pass

            meetings.append(
                {
                    "meeting_name": e.get("name", "Teams Meeting"),
                    "duration_minutes": duration_minutes,
                    "start_time": start_str,
                }
            )
        return meetings
    except Exception as e:
        logger.error("Teams (from calendar) fetch failed: %s", e)
        return []
