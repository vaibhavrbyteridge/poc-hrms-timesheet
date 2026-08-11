"""Tool for retrieving Jira tickets assigned to a user.

This tool is invoked by the AI agent when it needs Jira context
(e.g., for create_entry or summarise_day intents). It calls
JiraService.get_user_tickets() to fetch cached or live data.

Requirement 14.1: Groq is reasoning engine only, never directly connects to external systems.
Requirement 14.2: External data access is tool-mediated only.
Requirement 14.5: Tool invocations timeout after 30 seconds.
Requirement 14.6: If a tool fails, inform user which tool failed and suggest alternatives.
"""

import asyncio
import logging
from uuid import UUID

from langchain_core.tools import tool

logger = logging.getLogger("app.agent.tools.get_jira_tickets")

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


async def _fetch_jira_tickets(user_id: str, days: int) -> list[dict]:
    """Internal function that calls JiraService.get_user_tickets().

    Creates a JiraService instance using the application settings and Redis client,
    then fetches the user's assigned Jira tickets.

    If settings or Redis are not available (e.g., during testing without
    infrastructure), raises ToolExecutionError with a descriptive message.
    """
    from app.services.jira_service import JiraService, JiraApiError

    try:
        from app.config import get_settings
        settings = get_settings()
    except Exception as e:
        raise ToolExecutionError(
            tool_name="get_jira_tickets",
            reason=f"Jira service configuration unavailable: {e}",
            alternatives=["get_calendar_events (to check calendar activity instead)"],
        )

    try:
        jira_service = JiraService(settings=settings)
        user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
        tickets = await jira_service.get_user_tickets(user_id=user_uuid, days=days)
        return [ticket.to_dict() for ticket in tickets]
    except JiraApiError as e:
        raise ToolExecutionError(
            tool_name="get_jira_tickets",
            reason=str(e),
            alternatives=["get_calendar_events (to check calendar activity instead)"],
        )


@tool
async def get_jira_tickets(user_id: str, days: int = 14) -> list[dict]:
    """Retrieve Jira tickets assigned to a user, updated within N days.

    Args:
        user_id: The authenticated user's ID.
        days: Number of days to look back for updated issues (default 14).

    Returns:
        List of Jira ticket dicts with keys: ticket_id, summary, story_points,
        status, sprint_name.
        Returns empty list if no tickets found.

    Raises:
        ToolExecutionError: If the tool times out or encounters an error.
    """
    logger.info(
        "get_jira_tickets called for user=%s, days=%d",
        user_id,
        days,
    )
    try:
        result = await asyncio.wait_for(
            _fetch_jira_tickets(user_id, days),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        return result
    except asyncio.TimeoutError:
        logger.error(
            "get_jira_tickets timed out after %ds for user=%s",
            TOOL_TIMEOUT_SECONDS,
            user_id,
        )
        raise ToolExecutionError(
            tool_name="get_jira_tickets",
            reason=f"Timed out after {TOOL_TIMEOUT_SECONDS} seconds",
            alternatives=["get_calendar_events (to check calendar activity instead)"],
        )
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.exception(
            "get_jira_tickets failed for user=%s: %s", user_id, str(e)
        )
        raise ToolExecutionError(
            tool_name="get_jira_tickets",
            reason=str(e),
            alternatives=["get_calendar_events (to check calendar activity instead)"],
        )
