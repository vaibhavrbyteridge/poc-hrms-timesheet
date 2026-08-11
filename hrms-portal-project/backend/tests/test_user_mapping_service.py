"""Tests for UserMappingService.

Tests verify:
- resolve_user returns the correct User when email matches (Req 2.2)
- resolve_user raises UserNotFoundError when email does not match (Req 2.3)
- ensure_bot_user creates a new BotUser when none exists
- ensure_bot_user updates existing BotUser on subsequent calls
- ensure_bot_user links HRMS user_id when email matches an HRMS user
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.exceptions import UserNotFoundError
from app.services.user_mapping_service import UserMappingService


# =============================================================================
# Helpers
# =============================================================================


def make_mock_user(user_id=None, email="test@example.com", name="Test User"):
    """Create a mock User object."""
    user = MagicMock()
    user.id = user_id or uuid4()
    user.email = email
    user.name = name
    return user


def make_mock_bot_user(
    teams_user_id="teams-001",
    email="test@example.com",
    display_name="Test User",
    user_id=None,
):
    """Create a mock BotUser object."""
    bot_user = MagicMock()
    bot_user.teams_user_id = teams_user_id
    bot_user.email = email
    bot_user.display_name = display_name
    bot_user.user_id = user_id
    bot_user.last_active_at = datetime.utcnow()
    return bot_user


def make_mock_db_session(scalar_return=None):
    """Create a mock AsyncSession with configurable scalar_one_or_none result."""
    db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = scalar_return
    db.execute.return_value = mock_result
    db.flush = AsyncMock()
    return db


# =============================================================================
# resolve_user tests
# =============================================================================


class TestResolveUser:
    """Tests for UserMappingService.resolve_user."""

    @pytest.mark.asyncio
    async def test_returns_user_when_email_matches(self):
        """resolve_user returns User when email exists in HRMS (Req 2.2)."""
        mock_user = make_mock_user(email="alice@company.com")
        db = make_mock_db_session(scalar_return=mock_user)

        service = UserMappingService(db)
        result = await service.resolve_user("alice@company.com")

        assert result == mock_user
        db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_user_not_found_when_no_match(self):
        """resolve_user raises UserNotFoundError when email not found (Req 2.3)."""
        db = make_mock_db_session(scalar_return=None)

        service = UserMappingService(db)

        with pytest.raises(UserNotFoundError) as exc_info:
            await service.resolve_user("unknown@example.com")

        assert "unknown@example.com" in exc_info.value.message
        assert exc_info.value.details["email"] == "unknown@example.com"

    @pytest.mark.asyncio
    async def test_user_not_found_has_404_status(self):
        """UserNotFoundError has HTTP 404 status code."""
        db = make_mock_db_session(scalar_return=None)

        service = UserMappingService(db)

        with pytest.raises(UserNotFoundError) as exc_info:
            await service.resolve_user("missing@example.com")

        assert exc_info.value.status_code == 404


# =============================================================================
# ensure_bot_user tests
# =============================================================================


class TestEnsureBotUser:
    """Tests for UserMappingService.ensure_bot_user."""

    @pytest.mark.asyncio
    async def test_creates_new_bot_user_when_not_exists(self):
        """ensure_bot_user creates a new BotUser record when no existing mapping."""
        db = AsyncMock()
        # First call: look up BotUser by teams_user_id → None
        # Second call: look up User by email → mock user
        mock_hrms_user = make_mock_user(email="alice@company.com")

        first_result = MagicMock()
        first_result.scalar_one_or_none.return_value = None  # No existing BotUser

        second_result = MagicMock()
        second_result.scalar_one_or_none.return_value = mock_hrms_user  # HRMS user found

        db.execute = AsyncMock(side_effect=[first_result, second_result])
        db.flush = AsyncMock()
        db.add = MagicMock()

        service = UserMappingService(db)
        result = await service.ensure_bot_user(
            teams_user_id="teams-001",
            email="alice@company.com",
            display_name="Alice",
        )

        db.add.assert_called_once()
        db.flush.assert_called_once()
        # The added BotUser should have the HRMS user_id set
        added_bot_user = db.add.call_args[0][0]
        assert added_bot_user.teams_user_id == "teams-001"
        assert added_bot_user.email == "alice@company.com"
        assert added_bot_user.display_name == "Alice"
        assert added_bot_user.user_id == mock_hrms_user.id

    @pytest.mark.asyncio
    async def test_creates_bot_user_without_hrms_link_when_email_not_found(self):
        """ensure_bot_user creates BotUser with user_id=None if email has no HRMS match."""
        db = AsyncMock()

        first_result = MagicMock()
        first_result.scalar_one_or_none.return_value = None  # No existing BotUser

        second_result = MagicMock()
        second_result.scalar_one_or_none.return_value = None  # No HRMS user

        db.execute = AsyncMock(side_effect=[first_result, second_result])
        db.flush = AsyncMock()
        db.add = MagicMock()

        service = UserMappingService(db)
        result = await service.ensure_bot_user(
            teams_user_id="teams-002",
            email="unknown@example.com",
            display_name="Unknown User",
        )

        db.add.assert_called_once()
        added_bot_user = db.add.call_args[0][0]
        assert added_bot_user.user_id is None

    @pytest.mark.asyncio
    async def test_updates_existing_bot_user(self):
        """ensure_bot_user updates existing record with new display_name and timestamp."""
        existing_bot_user = make_mock_bot_user(
            teams_user_id="teams-001",
            email="old@company.com",
            display_name="Old Name",
            user_id=uuid4(),
        )

        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_bot_user
        db.execute = AsyncMock(return_value=mock_result)
        db.flush = AsyncMock()

        service = UserMappingService(db)
        result = await service.ensure_bot_user(
            teams_user_id="teams-001",
            email="new@company.com",
            display_name="New Name",
        )

        assert result.email == "new@company.com"
        assert result.display_name == "New Name"
        db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_updates_bot_user_resolves_hrms_user_if_unlinked(self):
        """ensure_bot_user re-resolves HRMS user if bot_user.user_id is None."""
        existing_bot_user = make_mock_bot_user(
            teams_user_id="teams-003",
            email="alice@company.com",
            display_name="Alice",
            user_id=None,  # Not yet linked
        )

        mock_hrms_user = make_mock_user(email="alice@company.com")

        db = AsyncMock()
        # First call: find existing BotUser
        first_result = MagicMock()
        first_result.scalar_one_or_none.return_value = existing_bot_user

        # Second call: resolve HRMS user by email
        second_result = MagicMock()
        second_result.scalar_one_or_none.return_value = mock_hrms_user

        db.execute = AsyncMock(side_effect=[first_result, second_result])
        db.flush = AsyncMock()

        service = UserMappingService(db)
        result = await service.ensure_bot_user(
            teams_user_id="teams-003",
            email="alice@company.com",
            display_name="Alice",
        )

        assert result.user_id == mock_hrms_user.id
