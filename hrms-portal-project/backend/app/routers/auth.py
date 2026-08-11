"""Authentication router with login, logout, and user profile endpoints.

Endpoints:
- POST /api/auth/login  → Authenticate and return JWT token
- POST /api/auth/logout → Invalidate session (Req 1.4)
- GET  /api/auth/me     → Return current user profile (Req 2.1)

Error responses are opaque - they never reveal which credential is wrong (Req 1.2).
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database.engine import get_db_session
from app.dependencies import get_cached_settings
from app.schemas.auth import LoginRequest, LogoutResponse, TokenResponse
from app.schemas.user import UserProfile
from app.services.auth_service import (
    AccountLockedError,
    AuthService,
    InvalidCredentialsError,
)

logger = logging.getLogger("app.routers.auth")

router = APIRouter(prefix="/api/auth", tags=["auth"])


async def get_auth_service(
    settings: Annotated[Settings, Depends(get_cached_settings)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthService:
    """Provide an AuthService instance for dependency injection."""
    return AuthService(settings=settings, db=db)


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    credentials: LoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    """Authenticate user credentials and return a JWT access token.

    - Validates credential lengths (Req 1.7 - handled by Pydantic schema)
    - Checks account lockout status (Req 1.6)
    - Verifies credentials via bcrypt (Req 18.4)
    - Returns opaque error on failure (Req 1.2)
    - Returns JWT with 60-minute expiry on success (Req 1.3)
    """
    try:
        result = await auth_service.authenticate(
            username=credentials.username,
            password=credentials.password,
        )
        return TokenResponse(**result)

    except AccountLockedError:
        # 423 Locked - account temporarily locked (Req 1.6)
        raise HTTPException(
            status_code=423,
            detail="Account is temporarily locked due to too many failed login attempts. Please try again later.",
        )

    except InvalidCredentialsError:
        # 401 Unauthorized - opaque error message (Req 1.2)
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password.",
        )


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: Request,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> LogoutResponse:
    """Logout the current user and invalidate their session.

    Requires a valid Bearer token in the Authorization header.
    The middleware ensures the user is authenticated before reaching here.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    await auth_service.logout(user_id)
    return LogoutResponse()


@router.get("/me", response_model=UserProfile)
async def get_current_user(
    request: Request,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserProfile:
    """Return the profile of the currently authenticated user.

    Returns user's name, email, employee_id, role, manager_name, and manager_email.
    Manager fields may be null if no manager is assigned (Req 2.5).
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    user = await auth_service.get_user_profile(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    return UserProfile(
        id=user.id,
        name=user.name,
        email=user.email,
        employee_id=user.employee_id,
        role=user.role,
        manager_name=user.manager_name,
        manager_email=user.manager_email,
    )
