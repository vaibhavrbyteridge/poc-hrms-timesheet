"""KPI management endpoints.

Endpoints:
- GET    /api/kpis/quarters            → List all quarters (admin: all, user: active only)
- POST   /api/kpis/quarters            → Create a new quarter (admin only)
- GET    /api/kpis/quarters/{id}       → Get quarter with KPIs
- PUT    /api/kpis/quarters/{id}       → Update quarter (admin only)
- DELETE /api/kpis/quarters/{id}       → Delete quarter (admin only)
- POST   /api/kpis/quarters/{id}/kpis  → Add KPI to quarter (admin only)
- PUT    /api/kpis/{kpi_id}            → Update KPI (admin only)
- DELETE /api/kpis/{kpi_id}            → Delete KPI (admin only)
- GET    /api/kpis/my-progress         → Get current user's KPI progress
- GET    /api/kpis/my-progress/{quarter_id} → Get user's progress for specific quarter
- PUT    /api/kpis/{kpi_id}/complete   → Mark KPI as complete/incomplete

All endpoints require authentication (valid JWT).
"""

import logging
from typing import Annotated, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.schemas.kpi import (
    KPIQuarterCreate,
    KPIQuarterUpdate,
    KPIQuarterResponse,
    KPIQuarterWithKPIsResponse,
    KPIQuarterWithProgressResponse,
    KPIDefinitionCreate,
    KPIDefinitionUpdate,
    KPIDefinitionResponse,
    KPICompletionUpdate,
    KPICompletionResponse,
)
from app.services.kpi_service import KPIService, KPINotFoundError

logger = logging.getLogger("app.routers.kpi")

router = APIRouter(prefix="/api/kpis", tags=["kpis"])


async def get_kpi_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> KPIService:
    """Provide a KPIService instance for dependency injection."""
    return KPIService(db=db)


def _get_user_id(request: Request) -> UUID:
    """Extract authenticated user_id from request state."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UUID(user_id) if isinstance(user_id, str) else user_id


def _get_user_role(request: Request) -> str:
    """Extract user role from request state."""
    return getattr(request.state, "user_role", "user")


def _require_admin(request: Request) -> None:
    """Verify user has admin or manager role for KPI management."""
    role = _get_user_role(request)
    if role not in ("admin", "manager"):
        raise HTTPException(
            status_code=403,
            detail="Manager access required for this operation.",
        )


# ============================================================================
# Quarter Endpoints
# ============================================================================

@router.get("/quarters", response_model=List[KPIQuarterResponse])
async def list_quarters(
    request: Request,
    service: Annotated[KPIService, Depends(get_kpi_service)],
    active_only: Annotated[bool, Query(description="Show only active quarters")] = True,
) -> List[KPIQuarterResponse]:
    """List all KPI quarters.
    
    Admins and managers can see all quarters (including inactive).
    Regular users only see active quarters.
    """
    _get_user_id(request)  # Verify authenticated
    role = _get_user_role(request)
    
    # Non-managers can only see active quarters
    if role not in ("admin", "manager"):
        active_only = True
    
    return await service.get_quarters(active_only=active_only)


@router.post("/quarters", response_model=KPIQuarterResponse, status_code=201)
async def create_quarter(
    request: Request,
    data: KPIQuarterCreate,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIQuarterResponse:
    """Create a new KPI quarter. Admin only."""
    _require_admin(request)
    user_id = _get_user_id(request)
    return await service.create_quarter(user_id, data)


@router.get("/quarters/{quarter_id}", response_model=KPIQuarterWithKPIsResponse)
async def get_quarter(
    request: Request,
    quarter_id: UUID,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIQuarterWithKPIsResponse:
    """Get a quarter with all its KPI definitions."""
    _get_user_id(request)  # Verify authenticated
    try:
        return await service.get_quarter_with_kpis(quarter_id)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="Quarter not found.")


@router.put("/quarters/{quarter_id}", response_model=KPIQuarterResponse)
async def update_quarter(
    request: Request,
    quarter_id: UUID,
    data: KPIQuarterUpdate,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIQuarterResponse:
    """Update a KPI quarter. Admin only."""
    _require_admin(request)
    try:
        return await service.update_quarter(quarter_id, data)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="Quarter not found.")


@router.delete("/quarters/{quarter_id}")
async def delete_quarter(
    request: Request,
    quarter_id: UUID,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> dict:
    """Delete a KPI quarter and all its KPIs. Admin only."""
    _require_admin(request)
    try:
        await service.delete_quarter(quarter_id)
        return {"message": "Quarter deleted"}
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="Quarter not found.")


# ============================================================================
# KPI Definition Endpoints
# ============================================================================

@router.post("/quarters/{quarter_id}/kpis", response_model=KPIDefinitionResponse, status_code=201)
async def create_kpi(
    request: Request,
    quarter_id: UUID,
    data: KPIDefinitionCreate,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIDefinitionResponse:
    """Add a new KPI to a quarter. Admin only."""
    _require_admin(request)
    try:
        return await service.create_kpi(quarter_id, data)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="Quarter not found.")


@router.put("/{kpi_id}", response_model=KPIDefinitionResponse)
async def update_kpi(
    request: Request,
    kpi_id: UUID,
    data: KPIDefinitionUpdate,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIDefinitionResponse:
    """Update a KPI definition. Admin only."""
    _require_admin(request)
    try:
        return await service.update_kpi(kpi_id, data)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="KPI not found.")


@router.delete("/{kpi_id}")
async def delete_kpi(
    request: Request,
    kpi_id: UUID,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> dict:
    """Delete a KPI definition. Admin only."""
    _require_admin(request)
    try:
        await service.delete_kpi(kpi_id)
        return {"message": "KPI deleted"}
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="KPI not found.")


# ============================================================================
# User Progress Endpoints
# ============================================================================

@router.get("/my-progress", response_model=Optional[KPIQuarterWithProgressResponse])
async def get_my_current_progress(
    request: Request,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> Optional[KPIQuarterWithProgressResponse]:
    """Get current user's progress on the current active quarter."""
    user_id = _get_user_id(request)
    return await service.get_current_quarter_progress(user_id)


@router.get("/my-progress/{quarter_id}", response_model=KPIQuarterWithProgressResponse)
async def get_my_quarter_progress(
    request: Request,
    quarter_id: UUID,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPIQuarterWithProgressResponse:
    """Get current user's progress on a specific quarter."""
    user_id = _get_user_id(request)
    try:
        return await service.get_user_quarter_progress(user_id, quarter_id)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="Quarter not found.")


# ============================================================================
# KPI Document Upload (POC — parse a KPI/KRA document into the KPI tables)
# ============================================================================

@router.post("/upload-document")
async def upload_kpi_document(
    request: Request,
    service: Annotated[KPIService, Depends(get_kpi_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    file: UploadFile = File(...),
) -> dict:
    """Parse an uploaded KPI/KRA document and sync it into the KPI tables.

    POC: any authenticated user may upload. The user_id is taken only from the
    JWT (request state), never from the client or document.
    """
    user_id = _get_user_id(request)
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 10MB).")

    from app.services.kpi_document_service import KpiDocumentService

    try:
        return await KpiDocumentService(db).parse_and_sync(
            user_id, file.filename or "document", content
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/upload-status")
async def kpi_upload_status(
    request: Request,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> dict:
    """Report whether the user has synced KPI data (backs the KPI card status)."""
    user_id = _get_user_id(request)
    progress = await service.get_current_quarter_progress(user_id)
    if not progress:
        return {"status": "no_data", "quarter_name": None, "kpis": 0}
    return {
        "status": "data_synced",
        "quarter_name": progress.name,
        "kpis": progress.total_kpis,
    }


@router.put("/{kpi_id}/complete", response_model=KPICompletionResponse)
async def update_kpi_completion(
    request: Request,
    kpi_id: UUID,
    data: KPICompletionUpdate,
    service: Annotated[KPIService, Depends(get_kpi_service)],
) -> KPICompletionResponse:
    """Mark a KPI as complete or incomplete with optional note."""
    user_id = _get_user_id(request)
    try:
        return await service.update_kpi_completion(user_id, kpi_id, data)
    except KPINotFoundError:
        raise HTTPException(status_code=404, detail="KPI not found.")
