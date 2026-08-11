"""Timesheet CRUD endpoints.

Endpoints:
- POST   /api/timesheets           → Create a new timesheet entry (Req 3.1)
- GET    /api/timesheets           → List entries with filters (Req 4.1, 4.2, 4.3)
- PUT    /api/timesheets/{entry_id} → Update an existing entry (Req 5.1)
- DELETE /api/timesheets/{entry_id} → Delete an entry (Req 5.2)

All endpoints require authentication (valid JWT in Authorization header).
Every CUD operation produces a corresponding audit record (Req 12.1).
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.schemas.common import PaginatedResult
from app.schemas.timesheet import (
    TimesheetCreate,
    TimesheetFilter,
    TimesheetResponse,
    TimesheetUpdate,
)
from app.services.audit_service import AuditService
from app.services.timesheet_service import (
    ApprovedEntryError,
    EntryNotFoundError,
    OwnershipError,
    TimesheetService,
)

logger = logging.getLogger("app.routers.timesheets")

router = APIRouter(prefix="/api/timesheets", tags=["timesheets"])


async def get_timesheet_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> TimesheetService:
    """Provide a TimesheetService instance for dependency injection."""
    return TimesheetService(db=db)


async def get_audit_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuditService:
    """Provide an AuditService instance for dependency injection."""
    return AuditService(db=db)


def _get_user_id(request: Request) -> UUID:
    """Extract authenticated user_id from request state.

    The JWT auth middleware sets request.state.user_id for authenticated users.

    Raises:
        HTTPException: 401 if user is not authenticated.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UUID(user_id) if isinstance(user_id, str) else user_id


@router.post("", response_model=TimesheetResponse, status_code=201)
async def create_timesheet_entry(
    request: Request,
    entry: TimesheetCreate,
    service: Annotated[TimesheetService, Depends(get_timesheet_service)],
    audit_service: Annotated[AuditService, Depends(get_audit_service)],
) -> TimesheetResponse:
    """Create a new timesheet entry for the authenticated user.

    Validates entry fields via Pydantic schema (hours, jira_ref, description,
    entry_date, source). Returns 201 with the created entry on success.
    Records a 'create' audit log entry (Req 12.1).

    Errors:
    - 401: Not authenticated
    - 422: Validation failure (field-level errors)
    """
    user_id = _get_user_id(request)
    new_entry = await service.create_entry(user_id, entry)

    # Record audit log for create operation
    await audit_service.log_action(
        actor_id=user_id,
        action="create",
        entry_id=new_entry.id,
        details={
            "new_values": {
                "entry_date": str(new_entry.entry_date),
                "jira_ref": new_entry.jira_ref,
                "description": new_entry.description,
                "hours": float(new_entry.hours),
                "source": new_entry.source,
                "status": new_entry.status,
            }
        },
    )

    return TimesheetService._to_response(new_entry)


@router.get("", response_model=PaginatedResult[TimesheetResponse])
async def get_timesheet_entries(
    request: Request,
    service: Annotated[TimesheetService, Depends(get_timesheet_service)],
    start_date: Annotated[str | None, Query(description="Start date filter (YYYY-MM-DD)")] = None,
    end_date: Annotated[str | None, Query(description="End date filter (YYYY-MM-DD)")] = None,
    search: Annotated[str | None, Query(max_length=100, description="Search term for description/jira_ref")] = None,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=50, description="Entries per page (max 50)")] = 50,
) -> PaginatedResult[TimesheetResponse]:
    """Retrieve paginated timesheet entries for the authenticated user.

    Supports:
    - Date range filtering (inclusive, max 365 days span)
    - Case-insensitive search in description and jira_ref
    - Pagination (max 50 entries/page, ordered by created_at desc)

    Errors:
    - 401: Not authenticated
    - 422: Invalid date range (start > end or span > 365 days)
    """
    from datetime import date as date_type

    user_id = _get_user_id(request)

    # Parse date strings to date objects
    parsed_start = None
    parsed_end = None

    if start_date:
        try:
            parsed_start = date_type.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Invalid start_date format. Use YYYY-MM-DD.",
            )

    if end_date:
        try:
            parsed_end = date_type.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Invalid end_date format. Use YYYY-MM-DD.",
            )

    # Build and validate filter
    try:
        filters = TimesheetFilter(
            start_date=parsed_start,
            end_date=parsed_end,
            search=search,
            page=page,
            page_size=page_size,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return await service.get_entries(user_id, filters)


@router.put("/{entry_id}", response_model=TimesheetResponse)
async def update_timesheet_entry(
    request: Request,
    entry_id: UUID,
    update: TimesheetUpdate,
    service: Annotated[TimesheetService, Depends(get_timesheet_service)],
    audit_service: Annotated[AuditService, Depends(get_audit_service)],
) -> TimesheetResponse:
    """Update an existing timesheet entry.

    Only the entry owner can update. Approved entries are immutable.
    Records an 'update' audit log entry with previous and new values (Req 12.1).

    Errors:
    - 401: Not authenticated
    - 403: Entry belongs to another user
    - 404: Entry not found
    - 409: Entry is approved and cannot be modified
    - 422: Validation failure
    """
    user_id = _get_user_id(request)

    try:
        # Get previous values before update
        previous_entry = await service._get_entry(entry_id)
        previous_values = None
        if previous_entry:
            previous_values = {
                "entry_date": str(previous_entry.entry_date),
                "jira_ref": previous_entry.jira_ref,
                "description": previous_entry.description,
                "hours": float(previous_entry.hours),
                "source": previous_entry.source,
                "status": previous_entry.status,
            }

        updated_entry = await service.update_entry(user_id, entry_id, update)

        # Record audit log for update operation
        new_values = {
            "entry_date": str(updated_entry.entry_date),
            "jira_ref": updated_entry.jira_ref,
            "description": updated_entry.description,
            "hours": float(updated_entry.hours),
            "source": updated_entry.source,
            "status": updated_entry.status,
        }

        await audit_service.log_action(
            actor_id=user_id,
            action="update",
            entry_id=entry_id,
            details={
                "previous_values": previous_values,
                "new_values": new_values,
            },
        )

        return TimesheetService._to_response(updated_entry)
    except EntryNotFoundError:
        raise HTTPException(status_code=404, detail="Timesheet entry not found.")
    except OwnershipError:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to modify this entry.",
        )
    except ApprovedEntryError:
        raise HTTPException(
            status_code=409,
            detail="Approved entries cannot be modified.",
        )


@router.delete("/{entry_id}")
async def delete_timesheet_entry(
    request: Request,
    entry_id: UUID,
    service: Annotated[TimesheetService, Depends(get_timesheet_service)],
    audit_service: Annotated[AuditService, Depends(get_audit_service)],
) -> dict:
    """Delete a timesheet entry.

    Only the entry owner can delete. Approved entries are immutable.
    Records a 'delete' audit log entry with previous values (Req 12.1).

    Errors:
    - 401: Not authenticated
    - 403: Entry belongs to another user
    - 404: Entry not found
    - 409: Entry is approved and cannot be deleted
    """
    user_id = _get_user_id(request)

    try:
        # Get previous values before deletion for audit trail
        previous_entry = await service._get_entry(entry_id)
        if previous_entry is None:
            raise EntryNotFoundError(f"Timesheet entry {entry_id} not found.")

        # Check ownership before doing anything
        if previous_entry.user_id != user_id:
            raise OwnershipError("You do not have permission to delete this entry.")

        if previous_entry.status == "approved":
            raise ApprovedEntryError("Approved entries cannot be deleted.")

        previous_values = {
            "entry_date": str(previous_entry.entry_date),
            "jira_ref": previous_entry.jira_ref,
            "description": previous_entry.description,
            "hours": float(previous_entry.hours),
            "source": previous_entry.source,
            "status": previous_entry.status,
        }

        # Delete the entry first
        await service.delete_entry(user_id, entry_id)

        # Record audit log AFTER deletion with entry_id=None to avoid FK violation
        await audit_service.log_action(
            actor_id=user_id,
            action="delete",
            entry_id=None,
            details={"previous_values": previous_values, "deleted_entry_id": str(entry_id)},
        )

        return {"message": "Entry deleted"}
    except EntryNotFoundError:
        raise HTTPException(status_code=404, detail="Timesheet entry not found.")
    except OwnershipError:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete this entry.",
        )
    except ApprovedEntryError:
        raise HTTPException(
            status_code=409,
            detail="Approved entries cannot be deleted.",
        )
