"""Bot conversation management service.

Provides methods for managing bot conversations, sessions, and messages:
- get_or_create_conversation: Get existing or create new bot conversation
- create_session: Create a new bot session
- store_message: Persist a bot message
- get_conversation_history: Retrieve messages in chronological order

Requirements: 8.1, 8.2, 8.5, 8.6
"""

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bot_conversation import BotConversation
from app.models.bot_message import BotMessage
from app.models.bot_session import BotSession

logger = logging.getLogger("app.services.bot_conversation_service")


class BotConversationService:
    """Service for bot conversation lifecycle, session tracking, and message persistence."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_or_create_conversation(
        self, user_id: UUID, conversation_id: str
    ) -> BotConversation:
        """Get existing or create new bot conversation.

        If the conversation does not exist, atomically creates both a
        BotConversation and a BotSession record (Requirement 8.6).

        Args:
            user_id: The UUID of the HRMS user.
            conversation_id: The Teams conversation ID (e.g., "bot-001").

        Returns:
            The existing or newly created BotConversation instance.
        """
        stmt = select(BotConversation).where(
            BotConversation.conversation_id == conversation_id
        )
        result = await self.db.execute(stmt)
        conversation = result.scalar_one_or_none()

        if conversation is not None:
            logger.info(
                "Found existing conversation",
                extra={
                    "conversation_id": conversation_id,
                    "user_id": str(user_id),
                },
            )
            return conversation

        # Create new conversation and session atomically (Req 8.6)
        logger.info(
            "Creating new conversation with session",
            extra={
                "conversation_id": conversation_id,
                "user_id": str(user_id),
            },
        )

        now = datetime.utcnow()
        conversation = BotConversation(
            conversation_id=conversation_id,
            user_id=user_id,
            created_at=now,
            last_activity_at=now,
            status="active",
        )
        self.db.add(conversation)

        session = BotSession(
            user_id=user_id,
            conversation_id=conversation_id,
            started_at=now,
        )
        self.db.add(session)

        await self.db.flush()

        return conversation

    async def create_session(
        self, user_id: UUID, conversation_id: str
    ) -> BotSession:
        """Create a new bot session for an existing conversation.

        Args:
            user_id: The UUID of the session owner.
            conversation_id: The Teams conversation ID.

        Returns:
            The newly created BotSession instance.
        """
        logger.info(
            "Creating new session",
            extra={
                "conversation_id": conversation_id,
                "user_id": str(user_id),
            },
        )

        session = BotSession(
            user_id=user_id,
            conversation_id=conversation_id,
            started_at=datetime.utcnow(),
        )
        self.db.add(session)
        await self.db.flush()

        return session

    async def store_message(
        self,
        conversation_id: str,
        sender_type: str,
        content: str,
        message_format: str = "text",
    ) -> BotMessage:
        """Persist a bot message and update conversation last_activity_at.

        Args:
            conversation_id: The Teams conversation ID.
            sender_type: Either "user" or "bot".
            content: The message text or card JSON.
            message_format: One of "text", "adaptive_card", "suggestion".

        Returns:
            The newly created BotMessage instance.
        """
        now = datetime.utcnow()

        message = BotMessage(
            conversation_id=conversation_id,
            sender_type=sender_type,
            content=content,
            message_format=message_format,
            timestamp=now,
        )
        self.db.add(message)

        # Update last_activity_at on the conversation
        stmt = select(BotConversation).where(
            BotConversation.conversation_id == conversation_id
        )
        result = await self.db.execute(stmt)
        conversation = result.scalar_one_or_none()

        if conversation is not None:
            conversation.last_activity_at = now

        await self.db.flush()

        logger.info(
            "Stored message",
            extra={
                "conversation_id": conversation_id,
                "sender_type": sender_type,
                "message_format": message_format,
            },
        )

        return message

    async def get_conversation_history(
        self, conversation_id: str, limit: int = 50
    ) -> list[BotMessage]:
        """Retrieve messages for a conversation in chronological order.

        Args:
            conversation_id: The Teams conversation ID.
            limit: Maximum number of messages to return (default 50).

        Returns:
            List of BotMessage instances ordered by timestamp ASC.
        """
        stmt = (
            select(BotMessage)
            .where(BotMessage.conversation_id == conversation_id)
            .order_by(BotMessage.timestamp.asc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        messages = list(result.scalars().all())

        logger.info(
            "Retrieved conversation history",
            extra={
                "conversation_id": conversation_id,
                "message_count": len(messages),
                "limit": limit,
            },
        )

        return messages
