"""Compliance Agent node for the autonomous timesheet pipeline.

This node calculates the gap between identified hours and the required daily
target. It determines whether the timesheet is complete or if follow-up
questions are needed to account for remaining hours.

Requirements:
- 4.1: Calculate remaining_hours = Required_Daily_Hours - (meeting_hours + dev_hours)
- 4.2: When remaining_hours > 0, inform user of total hours and remaining gap
- 4.3: When remaining_hours <= 0, mark timesheet complete without follow-up questions
- 10.1: Do NOT ask generic questions like "How many hours did you work?"
- 10.2: Do NOT ask clarifying questions when sufficient data is available
- 10.3: Frame questions using specific context with numeric values
"""

import logging

from app.agent.services.config_service import AgentConfigService
from app.agent.state import AgentState

logger = logging.getLogger(__name__)


async def compliance_agent_node(
    state: AgentState,
    config_service: AgentConfigService | None = None,
) -> dict:
    """Calculate gap and determine if the timesheet is complete.

    This node performs the following:
    1. Retrieves the required daily hours from configuration
    2. Reads total_meeting_hours and total_dev_hours from state
    3. Calculates remaining_hours = required_daily_hours - (meeting + dev)
    4. Sets is_timesheet_complete = remaining_hours <= 0
    5. Generates an appropriate response:
       - If complete: a confirmation message (no follow-up questions)
       - If gap exists: a specific, contextual message with numeric values

    Args:
        state: The current AgentState with total_meeting_hours and total_dev_hours
               populated by the reasoning_agent_node.
        config_service: Optional config service for required daily hours.
                        If None, a default instance is created.

    Returns:
        Partial state update with remaining_hours, is_timesheet_complete, and response.
    """
    if config_service is None:
        config_service = AgentConfigService()

    required_daily_hours = config_service.get_required_daily_hours()

    total_meeting_hours: float = state.get("total_meeting_hours", 0.0)
    total_dev_hours: float = state.get("total_dev_hours", 0.0)
    total_identified_hours = round(total_meeting_hours + total_dev_hours, 2)

    remaining_hours = round(required_daily_hours - total_identified_hours, 2)
    is_timesheet_complete = remaining_hours <= 0

    logger.info(
        "Compliance Agent: required=%.2f, meetings=%.2f, dev=%.2f, "
        "remaining=%.2f, complete=%s",
        required_daily_hours,
        total_meeting_hours,
        total_dev_hours,
        remaining_hours,
        is_timesheet_complete,
    )

    if is_timesheet_complete:
        # Requirement 4.3: Do NOT ask follow-up questions when hours meet the target
        response = (
            f"Your timesheet is complete. I identified {total_identified_hours} hours "
            f"of activity ({total_meeting_hours} hours in meetings, "
            f"{total_dev_hours} hours in development), which meets the "
            f"daily target of {required_daily_hours} hours."
        )
    else:
        # Requirements 4.2, 10.3: Use specific numeric values, no generic questions
        response = (
            f"I found {total_identified_hours} hours of activity "
            f"({total_meeting_hours} hours in meetings, "
            f"{total_dev_hours} hours in development). "
            f"There are still {remaining_hours} hours unaccounted for. "
            f"What did you work on during that time?"
        )

    return {
        "remaining_hours": remaining_hours,
        "is_timesheet_complete": is_timesheet_complete,
        "response": response,
    }
