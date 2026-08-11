"""Tool for retrieving calendar events from Microsoft Graph.

This tool is invoked by the AI agent when it needs calendar context
(e.g., for summarise_day intent). It calls CalendarService.get_events()
to fetch cached or live data from Microsoft Graph API.

Requirement 14.1: Groq is reasoning engine only, never directly connects to external systems.
Requirement 14.2: External data access is tool-mediated only.
Requirement 14.5: Tool invocations timeout after 30 seconds.
Requirement 14.6: If a tool fails, inform user which tool failed and suggest alternatives.
"""

import asyncio
import logging
from datetime import date
from uuid import UUID

from langchain_core.tools import tool

logger = logging.getLogger("app.agent.tools.get_calendar_events")

TOOL_TIMEOUT_SECONDS = 30


class ToolExecutionError(Exception):
    """Raised when a tool invocation fails or times out."""

    def __init__(self, tool_name: str, reason: str, alternatives: list[str] | None = None):
        self.tool_name = tool_name
        self.reason = reason
        self.alternatives = alternatives or []
        super().__init__(self._build_message())

    def _build_message(self) -> str:
        msg = f"Tool '{self.tool_name}' failed: {self.reason}."
        if self.alternatives:
            alt_text = ", ".join(self.alternatives)
            msg += f" Suggested alternatives: {alt_text}."
        else:
            msg += " The operation cannot be completed at this time."
        return msg


async def _fetch_calendar_events(user_id: str, start_date: str, end_date: str) -> list[dict]:
    """Internal function that calls CalendarService.get_events().

    Creates a CalendarService instance using the application settings and Redis client,
    then fetches the user's calendar events for the given date range.

    If settings or Redis are not available (e.g., during testing without
    infrastructure), raises ToolExecutionError with a descriptive message.
    """
    from app.services.calendar_service import CalendarService, CalendarApiError, CalendarOAuthError, CalendarDateRangeError

    try:
        from app.config import get_settings
        settings = get_settings()
    except Exception as e:
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=f"Calendar service configuration unavailable: {e}",
            alternatives=["get_jira_tickets (to check Jira activity instead)"],
        )

    try:
        calendar_service = CalendarService(settings=settings)
        user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        events = await calendar_service.get_events(user_id=user_uuid, start=start, end=end)
        return [event.to_dict() for event in events]
    except CalendarOAuthError as e:
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=str(e),
            alternatives=["get_jira_tickets (to check Jira activity instead)"],
        )
    except CalendarDateRangeError as e:
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=str(e),
            alternatives=[],
        )
    except CalendarApiError as e:
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=str(e),
            alternatives=["get_jira_tickets (to check Jira activity instead)"],
        )


@tool
async def get_calendar_events(user_id: str, start_date: str, end_date: str) -> list[dict]:
    """Retrieve calendar events for a user within a date range.

    Args:
        user_id: The authenticated user's ID.
        start_date: Start date in ISO format (YYYY-MM-DD).
        end_date: End date in ISO format (YYYY-MM-DD).

    Returns:
        List of calendar event dicts with keys: name, start_time, end_time, attendees.
        Returns empty list if no events found.

    Raises:
        ToolExecutionError: If the tool times out or encounters an error.
    """
    logger.info(
        "get_calendar_events called for user=%s, range=%s to %s",
        user_id,
        start_date,
        end_date,
    )
    try:
        result = await asyncio.wait_for(
            _fetch_calendar_events(user_id, start_date, end_date),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        return result
    except asyncio.TimeoutError:
        logger.error(
            "get_calendar_events timed out after %ds for user=%s",
            TOOL_TIMEOUT_SECONDS,
            user_id,
        )
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=f"Timed out after {TOOL_TIMEOUT_SECONDS} seconds",
            alternatives=["get_jira_tickets (to check Jira activity instead)"],
        )
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.exception(
            "get_calendar_events failed for user=%s: %s", user_id, str(e)
        )
        raise ToolExecutionError(
            tool_name="get_calendar_events",
            reason=str(e),
            alternatives=["get_jira_tickets (to check Jira activity instead)"],
        )
