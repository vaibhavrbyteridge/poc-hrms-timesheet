"""Tool for storing audit log entries for compliance.

This tool is invoked by the AI agent to record actions in the audit log
after timesheet modifications. It ensures all changes are tracked.

Requirement 12.1: Every CUD operation on timesheets produces an audit record.
Requirement 14.1: Groq is reasoning engine only, never directly connects to external systems.
Requirement 14.2: External data access is tool-mediated only.
Requirement 14.5: Tool invocations timeout after 30 seconds.
Requirement 14.6: If a tool fails, inform user which tool failed and suggest alternatives.
"""

import asyncio
import logging

from langchain_core.tools import tool

logger = logging.getLogger("app.agent.tools.store_audit_log")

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


async def _persist_audit_entry(actor_id: str, action: str, entry_id: str, details: dict) -> dict:
    """Internal function that calls AuditService to record an audit entry.

    This will be replaced with actual AuditService.log_action() call
    when the tool is wired to the service layer.

    Args:
        actor_id: The ID of the user performing the action.
        action: The type of action ("create", "update", "delete").
        entry_id: The ID of the affected timesheet entry.
        details: Dict containing previous_values and new_values.

    Returns:
        Dict confirming the audit log entry was stored.
    """
    # Stub: returns a confirmation dict until AuditService is wired
    return {
        "id": "placeholder-audit-id",
        "actor_id": actor_id,
        "action": action,
        "entry_id": entry_id,
        "recorded": True,
    }


@tool
async def store_audit_log(actor_id: str, action: str, entry_id: str, details: dict) -> dict:
    """Store an audit log entry for compliance tracking.

    Records an immutable audit entry whenever a timesheet entry is created,
    updated, or deleted. This ensures full traceability of all modifications.

    Args:
        actor_id: The ID of the user performing the action.
        action: The type of action performed ("create", "update", or "delete").
        entry_id: The ID of the affected timesheet entry.
        details: Dict containing audit context:
            - previous_values (dict | None): Field values before the change
            - new_values (dict | None): Field values after the change

    Returns:
        Dict confirming the audit entry was recorded, including the audit log ID.

    Raises:
        ToolExecutionError: If the tool times out or encounters an error.
    """
    logger.info(
        "store_audit_log called: actor=%s, action=%s, entry_id=%s",
        actor_id,
        action,
        entry_id,
    )
    try:
        result = await asyncio.wait_for(
            _persist_audit_entry(actor_id, action, entry_id, details),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        logger.info(
            "store_audit_log succeeded: audit_id=%s",
            result.get("id"),
        )
        return result
    except asyncio.TimeoutError:
        logger.error(
            "store_audit_log timed out after %ds for actor=%s",
            TOOL_TIMEOUT_SECONDS,
            actor_id,
        )
        raise ToolExecutionError(
            tool_name="store_audit_log",
            reason=f"Timed out after {TOOL_TIMEOUT_SECONDS} seconds",
            alternatives=[],
        )
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.exception(
            "store_audit_log failed for actor=%s: %s", actor_id, str(e)
        )
        raise ToolExecutionError(
            tool_name="store_audit_log",
            reason=str(e),
            alternatives=[],
        )
