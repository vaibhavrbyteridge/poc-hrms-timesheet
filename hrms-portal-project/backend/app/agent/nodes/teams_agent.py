"""Teams Agent node for the autonomous timesheet pipeline.

This node retrieves Microsoft Teams meeting participation records for the
target date and transforms them into TeamsActivity dicts on the agent state.

Requirements:
- 1.4: Retrieve all Teams meeting participation records for the requested day
- 1.6: If the data source is unavailable, proceed with remaining sources and
       notify the user which source was unavailable
- 9.5: If the sub-agent encounters an unrecoverable error, log the error and
       continue the pipeline with available data
"""

import asyncio
import logging
from datetime import date, datetime, timedelta

from app.agent.state import AgentState

logger = logging.getLogger(__name__)

TOOL_TIMEOUT_SECONDS = 30


async def _fetch_teams_meetings(user_id: str, target_date: str) -> list[dict]:
    """Fetch Teams meeting participation records for the target date.

    Attempts to use a TeamsService if available. If no Teams service is
    configured or reachable, returns an empty list gracefully.

    Args:
        user_id: The authenticated user's ID.
        target_date: ISO date string (YYYY-MM-DD) for which to retrieve meetings.

    Returns:
        List of raw meeting dicts from the Teams service, or empty list if
        the service is unavailable.
    """
    try:
        from app.services.teams_service import TeamsService, TeamsApiError
    except ImportError:
        logger.info(
            "TeamsService not available (module not found). "
            "Returning empty meetings list for user=%s, date=%s",
            user_id,
            target_date,
        )
        return []

    try:
        from app.config import get_settings

        settings = get_settings()
    except Exception as e:
        logger.warning(
            "Teams service configuration unavailable: %s. "
            "Returning empty meetings list.",
            e,
        )
        return []

    try:
        teams_service = TeamsService(settings=settings)
        target = date.fromisoformat(target_date)
        meetings = await teams_service.get_meetings(user_id=user_id, date=target)
        return [meeting.to_dict() for meeting in meetings]
    except TeamsApiError as e:
        logger.warning(
            "Teams API error for user=%s, date=%s: %s",
            user_id,
            target_date,
            e,
        )
        raise
    except Exception as e:
        logger.warning(
            "Unexpected error fetching Teams meetings for user=%s, date=%s: %s",
            user_id,
            target_date,
            e,
        )
        raise


def _transform_to_teams_activities(raw_meetings: list[dict]) -> list[dict]:
    """Transform raw meeting records into TeamsActivity dicts.

    Each TeamsActivity contains:
        - meeting_name: str
        - duration_minutes: int
        - start_time: str (ISO datetime)

    Args:
        raw_meetings: List of raw meeting dicts from the Teams service.

    Returns:
        List of TeamsActivity-shaped dicts.
    """
    activities: list[dict] = []
    for meeting in raw_meetings:
        # Extract meeting name
        meeting_name = (
            meeting.get("meeting_name")
            or meeting.get("subject")
            or meeting.get("name")
            or "Unnamed Meeting"
        )

        # Extract start time
        start_time = meeting.get("start_time") or meeting.get("startDateTime") or ""

        # Calculate duration in minutes
        duration_minutes = meeting.get("duration_minutes")
        if duration_minutes is None:
            # Try to compute from start/end times
            end_time = meeting.get("end_time") or meeting.get("endDateTime")
            if start_time and end_time:
                try:
                    start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
                    delta = end_dt - start_dt
                    duration_minutes = int(delta.total_seconds() / 60)
                except (ValueError, TypeError):
                    duration_minutes = 0
            else:
                duration_minutes = 0

        activities.append(
            {
                "meeting_name": meeting_name,
                "duration_minutes": max(0, duration_minutes),
                "start_time": start_time,
            }
        )

    return activities


async def teams_agent_node(state: AgentState) -> dict:
    """Fetch Teams meeting records and return structured TeamsActivity data.

    This node:
    1. Retrieves Teams meeting participation records for the target date
    2. Transforms raw results into list[TeamsActivity] dicts
    3. On success: sets teams_activities on state
    4. On failure: appends error to agent_errors, returns empty teams_activities

    The node handles failures gracefully—if the Teams service is unavailable
    or errors occur, it logs the issue and returns empty data so the pipeline
    can continue with other available sources (Requirement 1.6, 9.5).

    Args:
        state: The current AgentState with user_id and target_date.

    Returns:
        Partial state update with teams_activities and optionally agent_errors.
    """
    user_id = state.get("user_id", "")
    target_date = state.get("target_date") or date.today().isoformat()

    logger.info(
        "Teams Agent: fetching meetings for user=%s, date=%s",
        user_id,
        target_date,
    )

    try:
        raw_meetings = await asyncio.wait_for(
            _fetch_teams_meetings(user_id, target_date),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        teams_activities = _transform_to_teams_activities(raw_meetings)

        logger.info(
            "Teams Agent: retrieved %d meeting(s) for user=%s, date=%s",
            len(teams_activities),
            user_id,
            target_date,
        )

        return {
            "teams_activities": teams_activities,
        }

    except asyncio.TimeoutError:
        error_msg = (
            f"Teams Agent timed out after {TOOL_TIMEOUT_SECONDS}s "
            f"for user={user_id}, date={target_date}"
        )
        logger.error(error_msg)
        agent_errors = list(state.get("agent_errors") or [])
        agent_errors.append(
            {
                "agent": "teams_agent",
                "error": error_msg,
                "source": "teams",
            }
        )
        return {
            "teams_activities": [],
            "agent_errors": agent_errors,
        }

    except Exception as e:
        error_msg = (
            f"Teams Agent failed for user={user_id}, date={target_date}: {e}"
        )
        logger.error(error_msg)
        agent_errors = list(state.get("agent_errors") or [])
        agent_errors.append(
            {
                "agent": "teams_agent",
                "error": str(e),
                "source": "teams",
            }
        )
        return {
            "teams_activities": [],
            "agent_errors": agent_errors,
        }
