"""Persistence node for the LangGraph AI timesheet assistant.

This node persists confirmed draft timesheet entries via the update_timesheet
tool. It is only reached AFTER explicit user confirmation (Requirements 7.3, 7.4).

The persistence node:
1. Takes confirmed `draft_entries` from the agent state
2. Sets source to "ai_suggested" on each entry (Requirement 7.4)
3. Calls the update_timesheet tool for each entry
4. Records tool calls in the state audit trail
5. Generates a success or error response

Requirements:
- 7.3: Never persist without explicit confirmation
- 7.4: Confirmed entries get source "ai_suggested"
- 14.2: External data access is tool-mediated
"""

import logging
from datetime import datetime

from app.agent.state import AgentState

logger = logging.getLogger(__name__)


async def persistence_node(state: AgentState) -> dict:
    """Persist confirmed timesheet entries to the database via the update_timesheet tool.

    This node is only reached when user_confirmed is True (enforced by the
    route_after_confirmation conditional edge in graph.py).

    For each draft entry, it:
    - Sets source to "ai_suggested" (Requirement 7.4)
    - Calls the update_timesheet tool to persist
    - Tracks the tool invocation in tool_calls

    Args:
        state: The current AgentState with confirmed draft_entries.

    Returns:
        Partial state update with tool_calls, response, and cleared draft_entries.
    """
    draft_entries = state.get("draft_entries", [])
    user_id = state.get("user_id", "")
    tool_calls: list[dict] = list(state.get("tool_calls", []))

    if not draft_entries:
        logger.warning("Persistence node reached with no draft entries.")
        return {
            "response": "There are no entries to save.",
            "tool_calls": tool_calls,
            "draft_entries": [],
        }

    logger.info(
        "Persisting %d confirmed entries for user=%s",
        len(draft_entries),
        user_id,
    )

    persisted_entries: list[dict] = []
    failed_entries: list[dict] = []

    for entry in draft_entries:
        # Requirement 7.4: Set source to "ai_suggested" for confirmed AI suggestions
        entry_to_persist = {
            **entry,
            "source": "ai_suggested",
            "user_id": user_id,
        }

        tool_record = {
            "tool": "update_timesheet",
            "args": entry_to_persist,
            "status": "pending",
            "timestamp": datetime.utcnow().isoformat(),
        }

        try:
            result = await _persist_entry(entry_to_persist)
            tool_record["status"] = "success"
            tool_record["result"] = result
            persisted_entries.append(entry_to_persist)
        except Exception as e:
            logger.error(
                "Failed to persist entry: %s, error: %s",
                entry_to_persist.get("description", "unknown"),
                str(e),
            )
            tool_record["status"] = "failed"
            tool_record["error"] = str(e)
            failed_entries.append(entry_to_persist)

        tool_calls.append(tool_record)

    # Build response based on results
    response = _build_persistence_response(persisted_entries, failed_entries)

    return {
        "tool_calls": tool_calls,
        "response": response,
        "draft_entries": [],  # Clear drafts after persistence attempt
    }


async def _persist_entry(entry: dict) -> dict:
    """Persist a single timesheet entry via the update_timesheet tool.

    This function wraps the update_timesheet tool invocation. The tool
    will be fully connected when task 3.7 (tool definitions) is complete.
    For now it provides the interface and logging.

    Args:
        entry: Dict with keys: user_id, entry_date, jira_ref, description,
               hours, source ("ai_suggested").

    Returns:
        Dict with the persisted entry including its assigned ID.

    Raises:
        Exception: If the tool invocation fails.
    """
    # Import here to avoid circular imports and allow the tool to be
    # wired up in task 3.7 without modifying this node
    try:
        from app.agent.tools.update_timesheet import update_timesheet

        result = await update_timesheet(
            user_id=entry["user_id"],
            entry=entry,
        )
        return result
    except ImportError:
        # Tool not yet implemented (task 3.7) — log and raise
        logger.warning(
            "update_timesheet tool not yet available. "
            "Entry will be persisted once tool is connected."
        )
        raise RuntimeError(
            "update_timesheet tool is not yet implemented. "
            "It will be available after task 3.7 is completed."
        )


def _build_persistence_response(
    persisted: list[dict], failed: list[dict]
) -> str:
    """Build a human-readable response summarising the persistence results.

    Args:
        persisted: List of successfully persisted entry dicts.
        failed: List of entry dicts that failed to persist.

    Returns:
        Formatted response string.
    """
    if not persisted and not failed:
        return "There were no entries to save."

    parts: list[str] = []

    if persisted:
        if len(persisted) == 1:
            entry = persisted[0]
            parts.append(
                f"Done! I've saved your timesheet entry: "
                f"[{entry.get('jira_ref', 'N/A')}] "
                f"{entry.get('description', '')} — "
                f"{entry.get('hours', 0)}h on {entry.get('entry_date', 'today')}."
            )
        else:
            parts.append(
                f"Done! I've saved {len(persisted)} timesheet entries:"
            )
            for i, entry in enumerate(persisted, start=1):
                parts.append(
                    f"  {i}. [{entry.get('jira_ref', 'N/A')}] "
                    f"{entry.get('description', '')} — "
                    f"{entry.get('hours', 0)}h"
                )

    if failed:
        parts.append(
            f"\n⚠️ {len(failed)} entry/entries could not be saved due to "
            f"an error. Please try again or enter them manually."
        )

    return "\n".join(parts)
