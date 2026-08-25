import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database.engine import get_db_session
from app.dependencies import get_cached_settings, require_role
from app.services.jira_service import JiraApiError, JiraService
from app.models.todo_task import ToDoTask

logger = logging.getLogger("app.routers.jira")

router = APIRouter(prefix="/api/jira", tags=["jira"])


@router.get(
    "/tickets",
    dependencies=[Depends(require_role("user", "admin"))],
    summary="Get assigned Jira tickets for the authenticated user",
)
async def get_jira_tickets(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_cached_settings),
):
    """Retrieve assigned Jira tickets for the authenticated user.
    
    First tries to get tickets from the todo_tasks table (synced data).
    Falls back to direct Jira API call if no synced data exists.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
    
    # First, try to get from todo_tasks (synced Jira data)
    stmt = select(ToDoTask).where(
        and_(
            ToDoTask.user_id == user_uuid,
            ToDoTask.source == "jira",
            ToDoTask.status.in_(["active", "completed"]),
        )
    ).order_by(ToDoTask.fetched_at.desc())
    
    result = await db.execute(stmt)
    synced_tasks = result.scalars().all()
    
    if synced_tasks:
        # Return synced data from todo_tasks
        return [
            {
                "ticket_id": task.jira_ref or task.external_id,
                "summary": task.description or task.title,
                "story_points": task.story_points,
                "status": "Done" if task.status == "completed" else "In Progress",
                "sprint_name": task.project_name,
            }
            for task in synced_tasks
        ]
    
    # Fall back to direct Jira API call
    jira_service = JiraService(settings=settings)

    try:
        tickets = await jira_service.get_user_tickets(user_id=user_uuid, days=14)
        return [ticket.to_dict() for ticket in tickets]
    except JiraApiError as e:
        logger.warning("Jira API error for user=%s: %s", user_id, str(e))
        # Return empty list instead of error - better UX
        return []
    except Exception as e:
        logger.exception("Unexpected error fetching Jira tickets for user=%s", user_id)
        return []
