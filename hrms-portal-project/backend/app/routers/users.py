"""User profile router.

Endpoints:
- GET /api/users/me  → Return current authenticated user's profile (any role)
- GET /api/users     → Return all user profiles (admin-only, max 100)

Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.dependencies import require_role
from app.schemas.user import UserListResponse, UserProfile
from app.services.user_service import UserService

logger = logging.getLogger("app.routers.users")

router = APIRouter(prefix="/api/users", tags=["users"])


async def get_user_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserService:
    """Provide a UserService instance for dependency injection."""
    return UserService(db=db)


@router.get("/me", response_model=UserProfile)
async def get_my_profile(
    request: Request,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserProfile:
    """Return the profile of the currently authenticated user.

    Accessible by any authenticated user (both "user" and "admin" roles).
    Returns name, email, employee_id, role, manager_name (nullable),
    and manager_email (nullable).

    Requirements: 2.1, 2.5
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    user = await user_service.get_profile(user_id)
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


@router.get(
    "",
    response_model=UserListResponse,
    dependencies=[Depends(require_role("admin"))],
)
async def list_users(
    request: Request,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserListResponse:
    """Return all registered user profiles (admin-only).

    Returns a maximum of 100 profiles per response.
    Requires the "admin" role — "user" role receives 403.

    Requirements: 2.3, 2.4
    """
    users, total = await user_service.list_users(limit=100)

    items = [
        UserProfile(
            id=user.id,
            name=user.name,
            email=user.email,
            employee_id=user.employee_id,
            role=user.role,
            manager_name=user.manager_name,
            manager_email=user.manager_email,
        )
        for user in users
    ]

    return UserListResponse(items=items, total=total)
