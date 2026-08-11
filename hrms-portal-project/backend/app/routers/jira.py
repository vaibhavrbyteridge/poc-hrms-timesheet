import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import Settings
from app.dependencies import get_cached_settings, require_role
from app.services.jira_service import JiraApiError, JiraService

logger = logging.getLogger("app.routers.jira")

router = APIRouter(prefix="/api/jira", tags=["jira"])


@router.get(
    "/tickets",
    dependencies=[Depends(require_role("user", "admin"))],
    summary="Get assigned Jira tickets for the authenticated user",
)
async def get_jira_tickets(
    request: Request,
    settings: Settings = Depends(get_cached_settings),
):
    """Retrieve assigned Jira tickets for the authenticated user."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    jira_service = JiraService(settings=settings)

    try:
        user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
        tickets = await jira_service.get_user_tickets(user_id=user_uuid, days=14)
        return [ticket.to_dict() for ticket in tickets]
    except JiraApiError as e:
        logger.warning("Jira API error for user=%s: %s", user_id, str(e))
        raise HTTPException(status_code=503, detail="Jira service is currently unavailable.")
    except Exception as e:
        logger.exception("Unexpected error fetching Jira tickets for user=%s", user_id)
        raise HTTPException(status_code=500, detail="An unexpected error occurred.")
