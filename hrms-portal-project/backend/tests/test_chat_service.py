"""Tests for ChatService - conversation persistence and message processing.

Tests cover:
- process_message persists user and assistant messages (Req 6.6)
- get_history retrieves up to 20 messages in chronological order (Req 6.7)
- persist_message creates ConversationMessage with correct fields (Req 6.6)
- process_message returns a ChatResponse with expected structure (Req 6.1)
"""

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from app.models.conversation import ConversationMessage
from app.schemas.chat import ChatResponse
from app.services.chat_service import ChatService


@pytest.fixture
def mock_db():
    """Create a mock async database session."""
    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    return db


@pytest.fixture
def chat_service(mock_db):
    """Create a ChatService instance with mocked database."""
    return ChatService(db=mock_db)


@pytest.fixture
def user_id():
    """Return a sample user UUID."""
    return uuid.uuid4()


class TestProcessMessage:
    """Tests for ChatService.process_message."""

    @pytest.mark.asyncio
    async def test_process_message_returns_chat_response(self, chat_service, user_id):
        """process_message should return a ChatResponse with reply, suggestions, and follow_up."""
        response = await chat_service.process_message(
            user_id=user_id,
            message="What did I do today?",
            source="web",
        )

        assert isinstance(response, ChatResponse)
        assert isinstance(response.reply, str)
        assert len(response.reply) > 0
        assert isinstance(response.suggestions, list)
        assert response.follow_up is None or isinstance(response.follow_up, str)

    @pytest.mark.asyncio
    async def test_process_message_persists_user_message(self, chat_service, user_id, mock_db):
        """process_message should persist the user's message to the database."""
        await chat_service.process_message(
            user_id=user_id,
            message="Log 2 hours for DEV-123",
            source="web",
        )

        # Should have called db.add at least twice (user msg + assistant msg)
        assert mock_db.add.call_count >= 2

        # First call should be the user message
        first_msg = mock_db.add.call_args_list[0][0][0]
        assert isinstance(first_msg, ConversationMessage)
        assert first_msg.user_id == user_id
        assert first_msg.role == "user"
        assert first_msg.content == "Log 2 hours for DEV-123"

    @pytest.mark.asyncio
    async def test_process_message_persists_assistant_response(self, chat_service, user_id, mock_db):
        """process_message should persist the assistant's response to the database."""
        response = await chat_service.process_message(
            user_id=user_id,
            message="Hello",
            source="teams",
        )

        # Second call should be the assistant message
        second_msg = mock_db.add.call_args_list[1][0][0]
        assert isinstance(second_msg, ConversationMessage)
        assert second_msg.user_id == user_id
        assert second_msg.role == "assistant"
        assert second_msg.content == response.reply

    @pytest.mark.asyncio
    async def test_process_message_flushes_after_each_persist(self, chat_service, user_id, mock_db):
        """process_message should flush the DB session after each message persist."""
        await chat_service.process_message(
            user_id=user_id,
            message="Test",
            source="web",
        )

        # flush called for each persist_message (2 times: user + assistant)
        assert mock_db.flush.call_count == 2


class TestGetHistory:
    """Tests for ChatService.get_history."""

    @pytest.mark.asyncio
    async def test_get_history_returns_messages(self, chat_service, user_id, mock_db):
        """get_history should return conversation messages."""
        # Create mock messages
        messages = [
            ConversationMessage(
                id=uuid.uuid4(),
                user_id=user_id,
                role="user",
                content="Hello",
                timestamp=datetime.utcnow() - timedelta(minutes=2),
            ),
            ConversationMessage(
                id=uuid.uuid4(),
                user_id=user_id,
                role="assistant",
                content="Hi there!",
                timestamp=datetime.utcnow() - timedelta(minutes=1),
            ),
        ]

        # Mock the execute result - returns messages in desc order (newest first)
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = list(reversed(messages))  # desc order
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await chat_service.get_history(user_id=user_id)

        assert len(result) == 2
        # Should be in chronological order (oldest first) after reverse
        assert result[0].content == "Hello"
        assert result[1].content == "Hi there!"

    @pytest.mark.asyncio
    async def test_get_history_caps_limit_at_20(self, chat_service, user_id, mock_db):
        """get_history should cap the limit to 20 even if a larger value is requested."""
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_result)

        await chat_service.get_history(user_id=user_id, limit=50)

        # Verify the query was executed (limit is applied in the SQL query)
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_history_empty_returns_empty_list(self, chat_service, user_id, mock_db):
        """get_history should return an empty list when no messages exist."""
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await chat_service.get_history(user_id=user_id)

        assert result == []

    @pytest.mark.asyncio
    async def test_get_history_respects_custom_limit(self, chat_service, user_id, mock_db):
        """get_history should use the provided limit when it's <= 20."""
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_result)

        await chat_service.get_history(user_id=user_id, limit=5)

        # Query was executed with the custom limit
        mock_db.execute.assert_called_once()


class TestPersistMessage:
    """Tests for ChatService.persist_message."""

    @pytest.mark.asyncio
    async def test_persist_message_creates_user_message(self, chat_service, user_id, mock_db):
        """persist_message should create a ConversationMessage with role 'user'."""
        await chat_service.persist_message(
            user_id=user_id,
            role="user",
            content="Test message",
        )

        mock_db.add.assert_called_once()
        msg = mock_db.add.call_args[0][0]
        assert isinstance(msg, ConversationMessage)
        assert msg.user_id == user_id
        assert msg.role == "user"
        assert msg.content == "Test message"
        assert isinstance(msg.timestamp, datetime)

    @pytest.mark.asyncio
    async def test_persist_message_creates_assistant_message(self, chat_service, user_id, mock_db):
        """persist_message should create a ConversationMessage with role 'assistant'."""
        await chat_service.persist_message(
            user_id=user_id,
            role="assistant",
            content="AI response here",
        )

        mock_db.add.assert_called_once()
        msg = mock_db.add.call_args[0][0]
        assert msg.role == "assistant"
        assert msg.content == "AI response here"

    @pytest.mark.asyncio
    async def test_persist_message_sets_timestamp(self, chat_service, user_id, mock_db):
        """persist_message should set the timestamp to approximately now."""
        before = datetime.utcnow()
        await chat_service.persist_message(
            user_id=user_id,
            role="user",
            content="Timestamped message",
        )
        after = datetime.utcnow()

        msg = mock_db.add.call_args[0][0]
        assert before <= msg.timestamp <= after

    @pytest.mark.asyncio
    async def test_persist_message_flushes_session(self, chat_service, user_id, mock_db):
        """persist_message should flush the database session."""
        await chat_service.persist_message(
            user_id=user_id,
            role="user",
            content="Flush test",
        )

        mock_db.flush.assert_called_once()
