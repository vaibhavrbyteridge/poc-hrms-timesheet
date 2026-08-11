"""Tool for retrieving conversation history for context.

This tool is invoked by the AI agent to maintain conversational context.
It retrieves up to the last 20 messages (Requirement 6.7).

Requirement 14.1: Groq is reasoning engine only, never directly connects to external systems.
Requirement 14.2: External data access is tool-mediated only.
Requirement 14.5: Tool invocations timeout after 30 seconds.
Requirement 14.6: If a tool fails, inform user which tool failed and suggest alternatives.
"""

import asyncio
import logging

from langchain_core.tools import tool

logger = logging.getLogger("app.agent.tools.retrieve_chat_history")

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


async def _fetch_chat_history(user_id: str, limit: int) -> list[dict]:
    """Internal function that calls ChatService.

    This will be replaced with actual ChatService.get_history() call
    when the tool is wired to the service layer.
    """
    # Stub: returns empty list until ChatService is connected in this context
    return []


@tool
async def retrieve_chat_history(user_id: str, limit: int = 20) -> list[dict]:
    """Retrieve conversation history for a user.

    Returns up to the last 20 messages ordered by timestamp for context.
    This cap is enforced per Requirement 6.7.

    Args:
        user_id: The authenticated user's ID.
        limit: Maximum number of messages to retrieve (capped at 20).

    Returns:
        List of message dicts with keys: role, content, timestamp.
        Returns empty list if no history is available.

    Raises:
        ToolExecutionError: If the tool times out or encounters an error.
    """
    effective_limit = min(limit, 20)
    logger.info(
        "retrieve_chat_history called for user=%s, limit=%d",
        user_id,
        effective_limit,
    )
    try:
        result = await asyncio.wait_for(
            _fetch_chat_history(user_id, effective_limit),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        return result
    except asyncio.TimeoutError:
        logger.error(
            "retrieve_chat_history timed out after %ds for user=%s",
            TOOL_TIMEOUT_SECONDS,
            user_id,
        )
        raise ToolExecutionError(
            tool_name="retrieve_chat_history",
            reason=f"Timed out after {TOOL_TIMEOUT_SECONDS} seconds",
            alternatives=[],
        )
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.exception(
            "retrieve_chat_history failed for user=%s: %s", user_id, str(e)
        )
        raise ToolExecutionError(
            tool_name="retrieve_chat_history",
            reason=str(e),
            alternatives=[],
        )
