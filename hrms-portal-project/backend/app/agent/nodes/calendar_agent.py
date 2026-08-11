"""Calendar Agent node for the autonomous timesheet pipeline.

This node retrieves calendar events for the target date and transforms them
into structured CalendarActivity records for the Reasoning Agent.

Requirements:
- 1.3: Query Calendar (Microsoft Graph) for meetings and scheduled events
- 1.6: If a data source is unavailable, continue with remaining sources
- 9.5: Each sub-agent operates on its own slice of state; no cross-contamination
"""

import logging
from datetime import datetime

from app.agent.models import CalendarActivity
from app.agent.state import AgentState
from app.agent.tools.get_calendar_events import get_calendar_events

logger = logging.getLogger(__name__)

# Threshold in hours to consider an event as all-day
_ALL_DAY_THRESHOLD_HOURS = 8.0


def _is_all_day(start_time: str, end_time: str) -> bool:
    """Determine if a calendar event is an all-day event based on duration.

    An event is considered all-day if its duration is >= 8 hours.

    Args:
        start_time: ISO datetime string for event start.
        end_time: ISO datetime string for event end.

    Returns:
        True if the event spans 8 or more hours.
    """
    try:
        start = datetime.fromisoformat(start_time)
        end = datetime.fromisoformat(end_time)
        duration_hours = (end - start).total_seconds() / 3600.0
        return duration_hours >= _ALL_DAY_THRESHOLD_HOURS
    except (ValueError, TypeError):
        return False


def _transform_event(raw_event: dict) -> CalendarActivity:
    """Transform a raw calendar event dict into a CalendarActivity.

    The get_calendar_events tool returns dicts with keys:
    name, start_time, end_time, attendees.

    This function maps them to the CalendarActivity TypedDict format,
    adding the computed is_all_day field.

    Args:
        raw_event: Dict from the get_calendar_events tool.

    Returns:
        A CalendarActivity TypedDict.
    """
    start_time = raw_event.get("start_time", "")
    end_time = raw_event.get("end_time", "")

    return CalendarActivity(
        event_name=raw_event.get("name", ""),
        start_time=start_time,
        end_time=end_time,
        attendees=raw_event.get("attendees", []),
        is_all_day=_is_all_day(start_time, end_time),
    )


async def calendar_agent_node(state: AgentState) -> dict:
    """Fetch calendar events via get_calendar_events tool, return structured activities.

    This node:
    1. Calls get_calendar_events with user_id, target_date as both start and end date
    2. Transforms raw event dicts into CalendarActivity TypedDicts
    3. On success: sets calendar_activities on state
    4. On failure: appends error to agent_errors, returns empty calendar_activities

    Args:
        state: The current AgentState with user_id and target_date.

    Returns:
        Partial state update with calendar_activities (and agent_errors on failure).
    """
    user_id = state.get("user_id", "")
    target_date = state.get("target_date") or ""
    agent_errors: list[dict] = list(state.get("agent_errors") or [])

    logger.info(
        "Calendar Agent: fetching events for user=%s, date=%s",
        user_id,
        target_date,
    )

    try:
        # Call the tool directly (invoke the underlying coroutine)
        raw_events = await get_calendar_events.ainvoke(
            {"user_id": user_id, "start_date": target_date, "end_date": target_date}
        )

        # Transform raw dicts into CalendarActivity TypedDicts
        calendar_activities: list[CalendarActivity] = [
            _transform_event(event) for event in raw_events
        ]

        logger.info(
            "Calendar Agent: retrieved %d events for user=%s on %s",
            len(calendar_activities),
            user_id,
            target_date,
        )

        return {"calendar_activities": calendar_activities}

    except Exception as exc:
        error_detail = {
            "agent": "calendar_agent",
            "error": str(exc),
            "target_date": target_date,
        }
        agent_errors.append(error_detail)

        logger.error(
            "Calendar Agent failed for user=%s on %s: %s",
            user_id,
            target_date,
            exc,
        )

        return {
            "calendar_activities": [],
            "agent_errors": agent_errors,
        }
