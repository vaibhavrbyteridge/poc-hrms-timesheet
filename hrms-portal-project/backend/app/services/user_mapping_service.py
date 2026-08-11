"""User mapping service for Teams-HRMS identity resolution.

Resolves Teams Replica user identity to HRMS user records using email address.
Manages the bot_users table for tracking identity mappings between systems.

Requirements: 2.2, 2.3
"""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import UserNotFoundError
from app.models.bot_user import BotUser
from app.models.user import User

logger = logging.getLogger("app.services.user_mapping_service")


class UserMappingService:
    """Service for resolving Teams user identities to HRMS user records."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def resolve_user(self, email: str) -> User:
        """Lookup HRMS user by email address.

        Args:
            email: The email address from the Bot Framework Activity 'from' field.

        Returns:
            The matched HRMS User record.

        Raises:
            UserNotFoundError: If no HRMS user matches the given email.
        """
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if user is None:
            logger.warning("No HRMS user found for email: %s", email)
            raise UserNotFoundError(
                message=f"No HRMS user found for email: {email}",
                details={"email": email},
            )

        logger.info("Resolved HRMS user %s for email %s", user.id, email)
        return user

    async def ensure_bot_user(
        self, teams_user_id: str, email: str, display_name: str
    ) -> BotUser:
        """Upsert a bot_users table entry for identity mapping.

        Creates a new BotUser record if one does not exist for the given
        teams_user_id, or updates the existing record with latest email,
        display_name, and activity timestamp.

        Args:
            teams_user_id: The Teams Replica user identifier.
            email: The user's email address.
            display_name: The user's display name in Teams.

        Returns:
            The created or updated BotUser record.
        """
        stmt = select(BotUser).where(BotUser.teams_user_id == teams_user_id)
        result = await self.db.execute(stmt)
        bot_user = result.scalar_one_or_none()

        if bot_user is None:
            # Resolve the HRMS user_id if possible (don't raise if not found)
            hrms_user_id = None
            user_stmt = select(User).where(User.email == email)
            user_result = await self.db.execute(user_stmt)
            hrms_user = user_result.scalar_one_or_none()
            if hrms_user is not None:
                hrms_user_id = hrms_user.id

            bot_user = BotUser(
                teams_user_id=teams_user_id,
                email=email,
                display_name=display_name,
                user_id=hrms_user_id,
                last_active_at=datetime.utcnow(),
            )
            self.db.add(bot_user)
            logger.info(
                "Created bot_user mapping: teams_user_id=%s, email=%s",
                teams_user_id,
                email,
            )
        else:
            # Update existing record
            bot_user.email = email
            bot_user.display_name = display_name
            bot_user.last_active_at = datetime.utcnow()

            # Re-resolve HRMS user if not already linked
            if bot_user.user_id is None:
                user_stmt = select(User).where(User.email == email)
                user_result = await self.db.execute(user_stmt)
                hrms_user = user_result.scalar_one_or_none()
                if hrms_user is not None:
                    bot_user.user_id = hrms_user.id

            logger.info(
                "Updated bot_user mapping: teams_user_id=%s, email=%s",
                teams_user_id,
                email,
            )

        await self.db.flush()
        return bot_user
