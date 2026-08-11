"""FastAPI dependency injection providers.

Provides shared dependencies (settings, database sessions, Redis clients)
that can be injected into route handlers and services.
"""

from functools import lru_cache
from typing import Callable

from fastapi import HTTPException, Request

from app.config import Settings, get_settings


@lru_cache
def get_cached_settings() -> Settings:
    """Return cached application settings singleton.

    Uses lru_cache to ensure settings are only loaded and validated once.
    If required environment variables are missing, the application will
    fail to start with a clear validation error.
    """
    return get_settings()


# Valid roles recognised by the system
VALID_ROLES = {"user", "admin"}


def require_role(*allowed_roles: str) -> Callable:
    """Create a FastAPI dependency that enforces role-based access control.

    This can be used as a per-route dependency to restrict access to specific roles.
    The middleware pipeline already handles 401 (no/invalid JWT) before this runs.

    Args:
        *allowed_roles: One or more role strings that are permitted access.

    Returns:
        A FastAPI dependency function.

    Usage:
        @router.get("/admin-only", dependencies=[Depends(require_role("admin"))])
        async def admin_endpoint(): ...

        @router.get("/any-auth", dependencies=[Depends(require_role("user", "admin"))])
        async def authenticated_endpoint(): ...

    Raises:
        HTTPException 401: If no user is authenticated (missing user_id on request state).
        HTTPException 403: If the user's role is missing, unrecognised, or not in allowed_roles.

    Requirements: 13.1, 13.2, 13.3, 13.4, 13.5
    """

    async def role_checker(request: Request) -> str:
        """Validate that the authenticated user has one of the allowed roles."""
        # Check authentication (should be set by JwtAuthMiddleware)
        user_id = getattr(request.state, "user_id", None)
        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
            )

        # Get role from request state
        role = getattr(request.state, "role", None)

        # Check for missing or unrecognised role (Req 13.4)
        if role is None or role not in VALID_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Access denied. Invalid or missing role.",
            )

        # Check if the user's role is in the allowed set (Req 13.2)
        if role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Access denied. Insufficient permissions.",
            )

        return role

    return role_checker
