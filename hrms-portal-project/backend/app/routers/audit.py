"""Audit log retrieval endpoint (admin-only).

Endpoints:
- GET /api/audit/logs → Retrieve filtered audit log entries (Req 12.2)

All endpoints require admin role authentication.
Audit entries are immutable - no PUT/PATCH/DELETE operations are exposed.
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.dependencies import require_role
from app.schemas.audit import AuditFilter
from app.schemas.common import PaginatedResult
from app.services.audit_service import AuditService

logger = logging.getLogger("app.routers.audit")

router = APIRouter(prefix="/api/audit", tags=["audit"])


async def get_audit_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuditService:
    """Provide an AuditService instance for dependency injection."""
    return AuditService(db=db)


@router.get(
    "/logs",
    response_model=PaginatedResult,
    dependencies=[Depends(require_role("admin"))],
)
async def get_audit_logs(
    request: Request,
    service: Annotated[AuditService, Depends(get_audit_service)],
    start_date: Annotated[str | None, Query(description="Start date filter (YYYY-MM-DD)")] = None,
    end_date: Annotated[str | None, Query(description="End date filter (YYYY-MM-DD)")] = None,
    user_id: Annotated[str | None, Query(description="Filter by user ID (UUID)")] = None,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Entries per page (max 100)")] = 100,
) -> PaginatedResult:
    """Retrieve paginated audit log entries with optional filtering.

    Admin-only endpoint. Supports filtering by:
    - Date range (inclusive start and end dates)
    - User ID (filters by actor who performed the action)

    Returns max 100 entries per response with pagination metadata.

    Errors:
    - 401: Not authenticated
    - 403: Non-admin role (enforced by require_role dependency)
    - 422: Invalid query parameters
    """
    from datetime import date as date_type

    # Parse date strings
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

    # Parse user_id if provided
    parsed_user_id = None
    if user_id:
        try:
            parsed_user_id = UUID(user_id)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Invalid user_id format. Must be a valid UUID.",
            )

    # Build filter and retrieve logs
    filters = AuditFilter(
        start_date=parsed_start,
        end_date=parsed_end,
        user_id=parsed_user_id,
        page=page,
        page_size=page_size,
    )

    return await service.get_logs(filters)
