"""User profile management service.

Provides methods for retrieving user profiles:
- get_profile: Get a single user's profile by ID
- list_users: Get all user profiles with a max of 100 per response (admin-only)

Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
"""

import logging
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User

logger = logging.getLogger("app.services.user_service")


class UserService:
    """Service for user profile management operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_profile(self, user_id: str | UUID) -> User | None:
        """Retrieve a user profile by ID.

        Args:
            user_id: The UUID of the user to retrieve.

        Returns:
            The User model instance, or None if not found.
            Profile includes name, email, employee_id, role,
            manager_name (nullable), and manager_email (nullable).
            (Req 2.1, 2.5)
        """
        stmt = select(User).where(User.id == str(user_id))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_users(self, limit: int = 100) -> tuple[list[User], int]:
        """Retrieve all registered user profiles.

        Returns a maximum of 100 profiles per response (Req 2.3).
        Each user has exactly one role: "user" or "admin" (Req 2.2).

        Args:
            limit: Maximum number of users to return (capped at 100).

        Returns:
            A tuple of (list of User models, total count).
        """
        # Cap limit at 100 per requirement 2.3
        effective_limit = min(limit, 100)

        # Get total count
        count_stmt = select(func.count()).select_from(User)
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar_one()

        # Get users
        stmt = select(User).order_by(User.name).limit(effective_limit)
        result = await self.db.execute(stmt)
        users = list(result.scalars().all())

        return users, total
