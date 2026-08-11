"""Confirmation gate node for the LangGraph AI timesheet assistant.

This node enforces the requirement that no timesheet entry is persisted
without explicit user confirmation (Requirements 7.2, 7.3, 7.5).

The node checks the `user_confirmed` field in the agent state:
- True → The graph routes to persistence (via route_after_confirmation)
- False → Generates a rejection response asking if the user wants to modify
- None → Generates a response presenting the draft entries for approval

The node itself does NOT route — it updates state so that the conditional
edge function `route_after_confirmation` in graph.py can direct flow.
"""

import logging

from app.agent.state import AgentState

logger = logging.getLogger(__name__)


def confirmation_node(state: AgentState) -> dict:
    """Gate for user confirmation on write operations.

    Checks the `user_confirmed` field to determine the appropriate state update.
    The actual routing is handled by `route_after_confirmation` in graph.py.

    Behaviour:
    - user_confirmed is True: Pass through. Persistence node will handle saving.
    - user_confirmed is False: Set response asking if user wants to modify.
    - user_confirmed is None: Present draft entries for approval.

    Args:
        state: The current AgentState with draft_entries and user_confirmed.

    Returns:
        Partial state update dict with user_confirmed and optionally response.
    """
    user_confirmed = state.get("user_confirmed")
    draft_entries = state.get("draft_entries", [])

    logger.info(
        "Confirmation node: user_confirmed=%s, draft_entries_count=%d",
        user_confirmed,
        len(draft_entries),
    )

    if user_confirmed is True:
        # User confirmed — proceed to persistence.
        # No response needed here; persistence node will set it.
        return {
            "user_confirmed": True,
        }

    if user_confirmed is False:
        # Requirement 7.5: Rejected entries → discard and ask if user wants to modify
        logger.info("User rejected draft entries, discarding suggestions.")
        return {
            "user_confirmed": False,
            "response": (
                "No problem — I've discarded those suggestions. "
                "Would you like me to modify the entries with different details, "
                "or would you prefer to start over with new information?"
            ),
        }

    # user_confirmed is None — present draft entries for approval
    # Requirement 7.2: Present entries and require explicit user approval
    if not draft_entries:
        logger.warning(
            "Confirmation node reached with no draft entries."
        )
        return {
            "user_confirmed": False,
            "response": (
                "I don't have any entries to confirm. "
                "Could you tell me more about what you'd like to log?"
            ),
        }

    # Format draft entries for presentation
    response_lines = [
        "Here are the entries I've prepared for you. "
        "Please confirm you'd like me to save them:\n"
    ]

    for i, entry in enumerate(draft_entries, start=1):
        project = entry.get("jira_ref", "N/A")
        description = entry.get("description", "No description")
        hours = entry.get("hours", 0)
        entry_date = entry.get("entry_date", "today")

        response_lines.append(
            f"{i}. [{project}] {description} — {hours}h on {entry_date}"
        )

    response_lines.append(
        "\nReply **yes** to confirm, or **no** to discard."
    )

    return {
        "user_confirmed": None,
        "confirmation_required": True,
        "response": "\n".join(response_lines),
    }
