"""Jira-related Strands tools.

Thin wrapper around JiraService for retrieving Jira tickets.
"""

import logging
from typing import Optional

from strands import tool

from app.agent.strands.context import get_user_context, run_async

logger = logging.getLogger("app.agent.strands.tools.jira")

TOOL_TIMEOUT_SECONDS = 30


@tool
def get_jira_tickets(days: Optional[int] = 14) -> str:
    """Retrieve Jira tickets assigned to the current user.

    Use this tool when the user asks about:
    - Their Jira work or tickets
    - Development tasks
    - Story points
    - Sprint work
    - What they worked on (as one of multiple sources)

    Args:
        days: Number of days to look back for updated issues. Default is 14 days.

    Returns:
        A formatted string listing the user's Jira tickets with ticket ID,
        summary, story points, status, and sprint name. Returns an error
        message if the Jira API is unavailable.
    """
    ctx = get_user_context()
    user_id = ctx.user_id
    
    logger.info("get_jira_tickets called for user=%s, days=%d", user_id, days or 14)
    
    try:
        # Run the async service call
        tickets = run_async(
            _fetch_jira_tickets(user_id, days or 14)
        )
        
        if not tickets:
            return "No Jira tickets found for the specified period."
        
        # Format tickets for the LLM
        lines = [f"Found {len(tickets)} Jira ticket(s):\n"]
        total_story_points = 0.0
        
        for ticket in tickets:
            ticket_id = ticket.get("ticket_id", "")
            summary = ticket.get("summary", "")[:100]
            status = ticket.get("status", "Unknown")
            story_points = ticket.get("story_points")
            sprint = ticket.get("sprint_name", "")
            
            sp_str = f"{story_points} SP" if story_points else "No SP"
            sprint_str = f" | Sprint: {sprint}" if sprint else ""
            
            lines.append(f"• [{ticket_id}] {summary}")
            lines.append(f"  Status: {status} | {sp_str}{sprint_str}")
            
            if story_points:
                total_story_points += float(story_points)
        
        if total_story_points > 0:
            lines.append(f"\nTotal story points: {total_story_points}")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error("Failed to fetch Jira tickets: %s", e, exc_info=True)
        return f"Unable to retrieve Jira tickets: {str(e)}"


async def _fetch_jira_tickets(user_id, days: int) -> list[dict]:
    """Internal async function to fetch Jira tickets via JiraService."""
    from app.services.jira_service import JiraService, JiraApiError
    from app.config import get_settings
    
    try:
        settings = get_settings()
        jira_service = JiraService(settings=settings)
        tickets = await jira_service.get_user_tickets(user_id=user_id, days=days)
        return [ticket.to_dict() for ticket in tickets]
    except JiraApiError as e:
        logger.warning("Jira API error for user=%s: %s", user_id, e)
        raise
    except Exception as e:
        logger.error("Unexpected error fetching Jira tickets: %s", e)
        raise
