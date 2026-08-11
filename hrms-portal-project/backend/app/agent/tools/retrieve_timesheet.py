"""Tool for retrieving existing timesheet entries for a user.

This tool is invoked by the AI agent when it needs timesheet context
(e.g., for query_entries, update_entry, or summarise_day intents).

Requirement 14.1: Groq is reasoning engine only, never directly connects to external systems.
Requirement 14.2: External data access is tool-mediated only.
Requirement 14.5: Tool invocations timeout after 30 seconds.
Requirement 14.6: If a tool fails, inform user which tool failed and suggest alternatives.
"""

import asyncio
import logging

from langchain_core.tools import tool

logger = logging.getLogger("app.agent.tools.retrieve_timesheet")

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


async def _fetch_timesheet_entries(user_id: str, start_date: str, end_date: str) -> list[dict]:
    """Internal function that calls TimesheetService.

    This will be replaced with actual TimesheetService.get_entries() call
    when the tool is wired to the service layer.
    """
    # Stub: returns empty list until TimesheetService is connected in this context
    return []


@tool
async def retrieve_timesheet(user_id: str, start_date: str, end_date: str) -> list[dict]:
    """Retrieve existing timesheet entries for a user within a date range.

    Args:
        user_id: The authenticated user's ID.
        start_date: Start date in ISO format (YYYY-MM-DD).
        end_date: End date in ISO format (YYYY-MM-DD).

    Returns:
        List of timesheet entry dicts with keys: id, entry_date, jira_ref,
        description, hours, status, source.
        Returns empty list if no entries found.

    Raises:
        ToolExecutionError: If the tool times out or encounters an error.
    """
    logger.info(
        "retrieve_timesheet called for user=%s, range=%s to %s",
        user_id,
        start_date,
        end_date,
    )
    try:
        result = await asyncio.wait_for(
            _fetch_timesheet_entries(user_id, start_date, end_date),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        return result
    except asyncio.TimeoutError:
        logger.error(
            "retrieve_timesheet timed out after %ds for user=%s",
            TOOL_TIMEOUT_SECONDS,
            user_id,
        )
        raise ToolExecutionError(
            tool_name="retrieve_timesheet",
            reason=f"Timed out after {TOOL_TIMEOUT_SECONDS} seconds",
            alternatives=[],
        )
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.exception(
            "retrieve_timesheet failed for user=%s: %s", user_id, str(e)
        )
        raise ToolExecutionError(
            tool_name="retrieve_timesheet",
            reason=str(e),
            alternatives=[],
        )
