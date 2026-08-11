import logging
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.config import Settings
from app.dependencies import get_cached_settings, require_role
from app.services.calendar_service import (
    CalendarApiError,
    CalendarDateRangeError,
    CalendarOAuthError,
    CalendarService,
)

logger = logging.getLogger("app.routers.calendar")

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get(
    "/events",
    dependencies=[Depends(require_role("user", "admin"))],
    summary="Get calendar events for the authenticated user",
)
async def get_calendar_events(
    request: Request,
    start_date: date = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: date = Query(..., description="End date (YYYY-MM-DD)"),
    settings: Settings = Depends(get_cached_settings),
):
    """Retrieve calendar events for the authenticated user within a date range."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    if end_date < start_date:
        raise HTTPException(status_code=422, detail="End date must be on or after start date.")

    calendar_service = CalendarService(settings=settings)

    try:
        user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
        events = await calendar_service.get_events(user_id=user_uuid, start=start_date, end=end_date)
        return [event.to_dict() for event in events]
    except CalendarDateRangeError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except CalendarOAuthError as e:
        raise HTTPException(status_code=401, detail="Microsoft Graph authentication expired.")
    except CalendarApiError as e:
        raise HTTPException(status_code=503, detail="Calendar service is currently unavailable.")
    except Exception as e:
        logger.exception("Unexpected error fetching calendar events for user=%s", user_id)
        raise HTTPException(status_code=500, detail="An unexpected error occurred.")
