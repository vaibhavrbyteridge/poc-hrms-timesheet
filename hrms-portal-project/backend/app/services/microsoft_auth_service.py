"""Microsoft delegated-OAuth session management for HRMS users.

Ties the authenticated HRMS user (by id/email) to a Microsoft Graph delegated
token, persisting the token bundle in ``users.ms_graph_token_encrypted``.

POC note: the token is stored as plain JSON in that column. Proper
encryption-at-rest is documented as remaining work. Tokens are never logged.

Relationship (documented for the POC):

    HRMS user (JWT `sub` = users.id, users.email)
        -> Microsoft account/email (id_token preferred_username)
        -> Microsoft Graph delegated token (stored per user)
        -> Graph /me (always the signed-in Microsoft user)
"""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.user import User
from app.services.microsoft_graph_service import (
    GraphNotConnectedError,
    GraphToken,
    MicrosoftGraphService,
)

logger = logging.getLogger("app.services.microsoft_auth")


class MicrosoftAuthService:
    """Manages per-user Microsoft token persistence and validity."""

    def __init__(
        self,
        settings: Settings,
        db: AsyncSession,
        graph: Optional[MicrosoftGraphService] = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self.graph = graph or MicrosoftGraphService(settings=settings)

    # ------------------------------------------------------------------ #
    # Token persistence (uses existing users.ms_graph_token_encrypted)
    # ------------------------------------------------------------------ #
    async def _get_user(self, user_id: UUID) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def load_token(self, user_id: UUID) -> GraphToken:
        """Load and return a valid GraphToken, refreshing + persisting if needed.

        Raises GraphNotConnectedError if the user has never connected Microsoft.
        """
        user = await self._get_user(user_id)
        if user is None or not user.ms_graph_token_encrypted:
            raise GraphNotConnectedError(
                "Microsoft account is not connected for this user."
            )

        token = GraphToken.from_json(user.ms_graph_token_encrypted)
        token, refreshed = await self.graph.ensure_valid_token(token)
        if refreshed:
            await self._persist(user, token)
        return token

    async def save_token(self, user_id: UUID, token: GraphToken) -> None:
        """Persist a token bundle for an HRMS user."""
        user = await self._get_user(user_id)
        if user is None:
            raise GraphNotConnectedError("HRMS user not found for token storage.")
        await self._persist(user, token)

    async def _persist(self, user: User, token: GraphToken) -> None:
        # POC: stored as plain JSON. TODO: encrypt at rest before production.
        user.ms_graph_token_encrypted = token.to_json()
        await self.db.flush()
        logger.info("Stored Microsoft token for HRMS user=%s", user.id)

    async def disconnect(self, user_id: UUID) -> None:
        """Remove a user's stored Microsoft token."""
        user = await self._get_user(user_id)
        if user is not None:
            user.ms_graph_token_encrypted = None
            await self.db.flush()
            logger.info("Disconnected Microsoft for HRMS user=%s", user.id)

    async def is_connected(self, user_id: UUID) -> bool:
        user = await self._get_user(user_id)
        return bool(user and user.ms_graph_token_encrypted)

    async def get_status(self, user_id: UUID) -> dict:
        """Return a non-sensitive connection status for the UI."""
        user = await self._get_user(user_id)
        if user is None or not user.ms_graph_token_encrypted:
            return {"connected": False, "account": None}
        try:
            token = GraphToken.from_json(user.ms_graph_token_encrypted)
            return {
                "connected": True,
                "account": {
                    "email": token.account_email,
                    "name": token.account_name,
                },
            }
        except Exception:  # noqa: BLE001 - corrupt token blob
            return {"connected": False, "account": None}
