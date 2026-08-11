"""Health check endpoint for service readiness verification."""

import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.database.engine import get_engine

logger = logging.getLogger("app.routers.health")

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    """Check health of the application and its dependencies."""
    db_status = await _check_database()

    overall_status = "healthy" if db_status == "connected" else "degraded"

    return {
        "status": overall_status,
        "database": db_status,
    }


async def _check_database() -> str:
    """Check database connectivity by executing a simple query."""
    try:
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return "connected"
    except Exception as exc:
        logger.warning("Database health check failed: %s", str(exc))
        return "disconnected"
