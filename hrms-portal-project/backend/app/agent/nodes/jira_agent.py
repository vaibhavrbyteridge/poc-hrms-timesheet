"""Jira Agent node for the autonomous timesheet pipeline.

This node retrieves Jira tickets assigned to the user that were updated on
the target date, transforming raw tool output into structured JiraActivity dicts.

Requirements:
- 1.2: Retrieve all Jira tickets assigned to the user updated on the requested day
- 1.6: If Jira is unavailable, proceed with remaining sources and notify user
- 9.5: On unrecoverable error, log the error and continue the pipeline
"""

import logging
from datetime import UTC, datetime

from app.agent.models import JiraActivity
from app.agent.state import AgentState
from app.agent.tools.get_jira_tickets import ToolExecutionError, get_jira_tickets

logger = logging.getLogger(__name__)


def _transform_ticket(ticket: dict, target_date: str) -> JiraActivity:
    """Transform a raw Jira ticket dict into a JiraActivity TypedDict.

    Args:
        ticket: Raw dict from get_jira_tickets tool with keys:
            ticket_id, summary, story_points, status, sprint_name.
        target_date: ISO date string to use as fallback for updated_at.

    Returns:
        A JiraActivity TypedDict with standardized fields.
    """
    return JiraActivity(
        ticket_id=ticket.get("ticket_id", ""),
        summary=ticket.get("summary", ""),
        story_points=ticket.get("story_points"),
        status=ticket.get("status", ""),
        updated_at=ticket.get("updated_at", f"{target_date}T00:00:00"),
    )


async def jira_agent_node(state: AgentState) -> dict:
    """Fetch Jira tickets via get_jira_tickets tool, return structured activities.

    This node:
    1. Calls the get_jira_tickets tool with the user's ID and days=1
    2. Transforms raw results into JiraActivity typed dicts
    3. On success: sets jira_activities on state
    4. On failure: appends error to agent_errors and returns empty list

    Args:
        state: The current AgentState with user_id and target_date.

    Returns:
        Partial state update with jira_activities (and agent_errors on failure).
    """
    user_id = state.get("user_id", "")
    target_date = state.get("target_date", "")

    logger.info(
        "Jira Agent: fetching tickets for user=%s, target_date=%s",
        user_id,
        target_date,
    )

    try:
        # Call the existing get_jira_tickets tool with days=1 for the target date
        raw_tickets = await get_jira_tickets.ainvoke(
            {"user_id": user_id, "days": 1}
        )

        # Transform raw dicts into JiraActivity typed dicts
        jira_activities: list[JiraActivity] = [
            _transform_ticket(ticket, target_date)
            for ticket in raw_tickets
        ]

        logger.info(
            "Jira Agent: retrieved %d tickets for user=%s",
            len(jira_activities),
            user_id,
        )

        return {"jira_activities": jira_activities}

    except ToolExecutionError as e:
        logger.error(
            "Jira Agent: tool execution failed for user=%s: %s",
            user_id,
            str(e),
        )
        error_entry = {
            "source": "jira_agent",
            "error": str(e),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        existing_errors = list(state.get("agent_errors", []))
        existing_errors.append(error_entry)
        return {"jira_activities": [], "agent_errors": existing_errors}

    except Exception as e:
        logger.exception(
            "Jira Agent: unexpected error for user=%s: %s",
            user_id,
            str(e),
        )
        error_entry = {
            "source": "jira_agent",
            "error": f"Unexpected error: {str(e)}",
            "timestamp": datetime.now(UTC).isoformat(),
        }
        existing_errors = list(state.get("agent_errors", []))
        existing_errors.append(error_entry)
        return {"jira_activities": [], "agent_errors": existing_errors}
