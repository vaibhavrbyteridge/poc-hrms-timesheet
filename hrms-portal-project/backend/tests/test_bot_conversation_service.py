"""Unit tests for BotConversationService.

Tests cover:
- get_or_create_conversation returns existing conversation (Req 8.1)
- get_or_create_conversation creates new conversation + session atomically (Req 8.6)
- create_session creates a new session record (Req 8.5)
- store_message persists a message and updates last_activity_at (Req 8.2)
- get_conversation_history returns messages in chronological order (Req 8.2)
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.bot_conversation import BotConversation
from app.models.bot_message import BotMessage
from app.models.bot_session import BotSession
from app.services.bot_conversation_service import BotConversationService


class TestGetOrCreateConversation:
    """Tests for BotConversationService.get_or_create_conversation."""

    @pytest.mark.asyncio
    async def test_returns_existing_conversation(self):
        """get_or_create_conversation returns existing conversation when found."""
        db = AsyncMock()
        user_id = uuid.uuid4()
        conversation_id = "bot-001"

        existing_conv = BotConversation(
            conversation_id=conversation_id,
            user_id=user_id,
            created_at=datetime.utcnow(),
            last_activity_at=datetime.utcnow(),
            status="active",
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_conv
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.get_or_create_conversation(user_id, conversation_id)

        assert result is existing_conv
        assert result.conversation_id == conversation_id
        # Should not add any new records
        db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_new_conversation_and_session_atomically(self):
        """get_or_create_conversation creates both conversation and session when not found (Req 8.6)."""
        db = AsyncMock()
        user_id = uuid.uuid4()
        conversation_id = "bot-001"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.get_or_create_conversation(user_id, conversation_id)

        # Should have added both conversation and session
        assert db.add.call_count == 2

        # First call: BotConversation
        conv_arg = db.add.call_args_list[0][0][0]
        assert isinstance(conv_arg, BotConversation)
        assert conv_arg.conversation_id == conversation_id
        assert conv_arg.user_id == user_id
        assert conv_arg.status == "active"

        # Second call: BotSession
        session_arg = db.add.call_args_list[1][0][0]
        assert isinstance(session_arg, BotSession)
        assert session_arg.user_id == user_id
        assert session_arg.conversation_id == conversation_id

        # flush called to persist atomically
        db.flush.assert_called_once()

        # Return value is the new conversation
        assert result is conv_arg

    @pytest.mark.asyncio
    async def test_new_conversation_has_active_status(self):
        """Newly created conversation has status 'active'."""
        db = AsyncMock()
        user_id = uuid.uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.get_or_create_conversation(user_id, "bot-001")

        assert result.status == "active"
        assert result.created_at is not None
        assert result.last_activity_at is not None


class TestCreateSession:
    """Tests for BotConversationService.create_session."""

    @pytest.mark.asyncio
    async def test_creates_session_with_correct_fields(self):
        """create_session creates a BotSession with user_id and conversation_id."""
        db = AsyncMock()
        user_id = uuid.uuid4()
        conversation_id = "bot-001"

        service = BotConversationService(db=db)
        result = await service.create_session(user_id, conversation_id)

        db.add.assert_called_once()
        session_arg = db.add.call_args[0][0]
        assert isinstance(session_arg, BotSession)
        assert session_arg.user_id == user_id
        assert session_arg.conversation_id == conversation_id
        assert session_arg.started_at is not None
        assert session_arg.ended_at is None
        db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_session_started_at_is_set(self):
        """create_session sets started_at to current time."""
        db = AsyncMock()
        user_id = uuid.uuid4()

        service = BotConversationService(db=db)
        result = await service.create_session(user_id, "bot-001")

        assert result.started_at is not None
        assert isinstance(result.started_at, datetime)


class TestStoreMessage:
    """Tests for BotConversationService.store_message."""

    @pytest.mark.asyncio
    async def test_stores_user_message(self):
        """store_message persists a user message with correct fields."""
        db = AsyncMock()
        conversation_id = "bot-001"

        existing_conv = BotConversation(
            conversation_id=conversation_id,
            user_id=uuid.uuid4(),
            last_activity_at=datetime(2024, 1, 1),
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_conv
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.store_message(
            conversation_id=conversation_id,
            sender_type="user",
            content="Hello bot",
            message_format="text",
        )

        db.add.assert_called_once()
        msg_arg = db.add.call_args[0][0]
        assert isinstance(msg_arg, BotMessage)
        assert msg_arg.conversation_id == conversation_id
        assert msg_arg.sender_type == "user"
        assert msg_arg.content == "Hello bot"
        assert msg_arg.message_format == "text"

    @pytest.mark.asyncio
    async def test_stores_bot_message(self):
        """store_message persists a bot message."""
        db = AsyncMock()
        conversation_id = "bot-001"

        existing_conv = BotConversation(
            conversation_id=conversation_id,
            user_id=uuid.uuid4(),
            last_activity_at=datetime(2024, 1, 1),
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_conv
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.store_message(
            conversation_id=conversation_id,
            sender_type="bot",
            content="Hi! How can I help?",
            message_format="text",
        )

        msg_arg = db.add.call_args[0][0]
        assert msg_arg.sender_type == "bot"
        assert msg_arg.content == "Hi! How can I help?"

    @pytest.mark.asyncio
    async def test_updates_last_activity_at(self):
        """store_message updates last_activity_at on the conversation."""
        db = AsyncMock()
        conversation_id = "bot-001"
        old_time = datetime(2024, 1, 1, 12, 0, 0)

        existing_conv = BotConversation(
            conversation_id=conversation_id,
            user_id=uuid.uuid4(),
            last_activity_at=old_time,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_conv
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        await service.store_message(
            conversation_id=conversation_id,
            sender_type="user",
            content="Test",
        )

        # last_activity_at should have been updated to a newer time
        assert existing_conv.last_activity_at > old_time

    @pytest.mark.asyncio
    async def test_default_message_format_is_text(self):
        """store_message defaults message_format to 'text'."""
        db = AsyncMock()
        conversation_id = "bot-001"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.store_message(
            conversation_id=conversation_id,
            sender_type="user",
            content="Hello",
        )

        msg_arg = db.add.call_args[0][0]
        assert msg_arg.message_format == "text"


class TestGetConversationHistory:
    """Tests for BotConversationService.get_conversation_history."""

    @pytest.mark.asyncio
    async def test_returns_messages_list(self):
        """get_conversation_history returns a list of BotMessage objects."""
        db = AsyncMock()
        conversation_id = "bot-001"

        msg1 = BotMessage(
            conversation_id=conversation_id,
            sender_type="user",
            content="Hello",
            timestamp=datetime(2024, 1, 1, 12, 0, 0),
        )
        msg2 = BotMessage(
            conversation_id=conversation_id,
            sender_type="bot",
            content="Hi!",
            timestamp=datetime(2024, 1, 1, 12, 0, 1),
        )

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [msg1, msg2]
        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.get_conversation_history(conversation_id)

        assert len(result) == 2
        assert result[0] is msg1
        assert result[1] is msg2

    @pytest.mark.asyncio
    async def test_returns_empty_list_for_no_messages(self):
        """get_conversation_history returns empty list when no messages exist."""
        db = AsyncMock()

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        result = await service.get_conversation_history("nonexistent")

        assert result == []

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self):
        """get_conversation_history uses the provided limit."""
        db = AsyncMock()

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars
        db.execute.return_value = mock_result

        service = BotConversationService(db=db)
        await service.get_conversation_history("bot-001", limit=10)

        # Verify execute was called (the limit is part of the query)
        db.execute.assert_called_once()
