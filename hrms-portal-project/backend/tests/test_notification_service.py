"""Unit tests for NotificationService.

Tests:
- check_and_notify sends reminder when no entries exist on working day
- check_and_notify skips weekends
- check_and_notify respects daily notification limit (max 2)
- send_reminder delivers via Teams and records notification
- send_reminder retries on failure (2 retries with 5-min intervals)
- send_reminder discards after exhausting retries
- get_daily_count returns correct count from Redis and DB fallback
- post-meeting suggestions for events ≥15 min
- daily limit discards excess notifications (Req 11.5)
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from app.services.notification_service import (
    DAILY_NOTIFICATION_LIMIT,
    MAX_RETRIES,
    NotificationDeliveryError,
    NotificationService,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
def mock_settings():
    """Create mock settings."""
    settings = MagicMock()
    settings.redis_url = "redis://localhost:6379/0"
    return settings


@pytest_asyncio.fixture
def mock_redis():
    """Create mock Redis client."""
    redis_client = AsyncMock()
    redis_client.get = AsyncMock(return_value=None)
    redis_client.setex = AsyncMock()
    redis_client.pipeline = MagicMock()
    pipe = AsyncMock()
    pipe.incr = MagicMock()
    pipe.expire = MagicMock()
    pipe.execute = AsyncMock()
    redis_client.pipeline.return_value = pipe
    return redis_client


@pytest_asyncio.fixture
def mock_db():
    """Create mock async database session."""
    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest_asyncio.fixture
def mock_http_client():
    """Create mock HTTP client."""
    client = AsyncMock()
    return client


@pytest_asyncio.fixture
def notification_service(mock_settings, mock_redis, mock_db, mock_http_client):
    """Create NotificationService instance with mocked dependencies."""
    service = NotificationService(
        settings=mock_settings,
        redis_client=mock_redis,
        db=mock_db,
        http_client=mock_http_client,
    )
    return service


# ---------------------------------------------------------------------------
# Tests: get_daily_count
# ---------------------------------------------------------------------------


class TestGetDailyCount:
    """Tests for NotificationService.get_daily_count."""

    @pytest.mark.asyncio
    async def test_returns_cached_count(self, notification_service, mock_redis):
        """Should return count from Redis cache when available."""
        mock_redis.get = AsyncMock(return_value=b"1")
        user_id = uuid.uuid4()

        count = await notification_service.get_daily_count(user_id, date.today())

        assert count == 1

    @pytest.mark.asyncio
    async def test_falls_back_to_db_on_cache_miss(
        self, notification_service, mock_redis, mock_db
    ):
        """Should query DB when Redis cache misses."""
        mock_redis.get = AsyncMock(return_value=None)

        # Mock DB query result
        mock_result = MagicMock()
        mock_result.scalar.return_value = 2
        mock_db.execute = AsyncMock(return_value=mock_result)

        user_id = uuid.uuid4()
        count = await notification_service.get_daily_count(user_id, date.today())

        assert count == 2
        # Should have updated cache
        mock_redis.setex.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_zero_on_no_notifications(
        self, notification_service, mock_redis, mock_db
    ):
        """Should return 0 when no notifications exist."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_db.execute = AsyncMock(return_value=mock_result)

        user_id = uuid.uuid4()
        count = await notification_service.get_daily_count(user_id, date.today())

        assert count == 0


# ---------------------------------------------------------------------------
# Tests: check_and_notify
# ---------------------------------------------------------------------------


class TestCheckAndNotify:
    """Tests for NotificationService.check_and_notify."""

    @pytest.mark.asyncio
    async def test_skips_weekend(self, notification_service):
        """Should not send notifications on weekends."""
        user_id = uuid.uuid4()

        # Find next Saturday
        today = date.today()
        days_until_saturday = (5 - today.weekday()) % 7
        saturday = today + timedelta(days=days_until_saturday)

        with patch(
            "app.services.notification_service.date"
        ) as mock_date:
            mock_date.today.return_value = saturday
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)

            await notification_service.check_and_notify(user_id)

        # Should not have queried for entries or sent notification
        notification_service.db.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_when_daily_limit_reached(
        self, notification_service, mock_redis
    ):
        """Should skip when daily notification limit is already reached."""
        mock_redis.get = AsyncMock(return_value=b"2")  # Limit is 2
        user_id = uuid.uuid4()

        # Force a Monday
        today = date.today()
        days_until_monday = (0 - today.weekday()) % 7
        if days_until_monday == 0 and today.weekday() != 0:
            days_until_monday = 7
        monday = today + timedelta(days=days_until_monday) if today.weekday() != 0 else today

        with patch(
            "app.services.notification_service.date"
        ) as mock_date:
            mock_date.today.return_value = monday
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)

            await notification_service.check_and_notify(user_id)

        # Should not attempt to send
        notification_service.db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_when_entries_exist(
        self, notification_service, mock_redis, mock_db
    ):
        """Should skip when user already has entries for today."""
        mock_redis.get = AsyncMock(return_value=b"0")

        # DB returns 1 entry exists
        mock_result = MagicMock()
        mock_result.scalar.return_value = 1
        mock_db.execute = AsyncMock(return_value=mock_result)

        user_id = uuid.uuid4()

        # Force a Monday
        today = date.today()
        days_until_monday = (0 - today.weekday()) % 7
        monday = today + timedelta(days=days_until_monday) if today.weekday() != 0 else today

        with patch(
            "app.services.notification_service.date"
        ) as mock_date:
            mock_date.today.return_value = monday
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)

            await notification_service.check_and_notify(user_id)

        # Should not have added a notification
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_sends_reminder_when_no_entries_on_working_day(
        self, notification_service, mock_redis, mock_db, mock_http_client
    ):
        """Should send reminder when user has no entries on a working day."""
        # get_daily_count returns 0
        mock_redis.get = AsyncMock(return_value=b"0")

        # Setup sequential DB calls:
        # 1. get_daily_count DB fallback (shouldn't be called since cache returns 0)
        # 2. _user_has_entries_for_date returns 0
        # 3. send_reminder -> get_daily_count from cache
        # 4. flush/refresh for notification
        mock_result_no_entries = MagicMock()
        mock_result_no_entries.scalar.return_value = 0
        mock_db.execute = AsyncMock(return_value=mock_result_no_entries)

        # HTTP client returns 200 (Teams delivery success)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_http_client.post = AsyncMock(return_value=mock_response)

        user_id = uuid.uuid4()

        # Force a Monday
        today = date.today()
        days_until_monday = (0 - today.weekday()) % 7
        monday = today + timedelta(days=days_until_monday) if today.weekday() != 0 else today

        with patch(
            "app.services.notification_service.date"
        ) as mock_date:
            mock_date.today.return_value = monday
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)

            await notification_service.check_and_notify(user_id)

        # Should have added a notification record
        mock_db.add.assert_called()


# ---------------------------------------------------------------------------
# Tests: send_reminder
# ---------------------------------------------------------------------------


class TestSendReminder:
    """Tests for NotificationService.send_reminder."""

    @pytest.mark.asyncio
    async def test_successful_delivery(
        self, notification_service, mock_redis, mock_db, mock_http_client
    ):
        """Should deliver notification and return True on success."""
        mock_redis.get = AsyncMock(return_value=b"0")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_http_client.post = AsyncMock(return_value=mock_response)

        user_id = uuid.uuid4()
        result = await notification_service.send_reminder(
            user_id, "Test reminder"
        )

        assert result is True
        mock_db.add.assert_called()

    @pytest.mark.asyncio
    async def test_discards_when_daily_limit_reached(
        self, notification_service, mock_redis, mock_db
    ):
        """Should discard notification when daily limit is reached (Req 11.5)."""
        mock_redis.get = AsyncMock(return_value=b"2")  # Limit reached

        user_id = uuid.uuid4()
        result = await notification_service.send_reminder(
            user_id, "Test reminder"
        )

        assert result is False
        # Should still record as discarded
        mock_db.add.assert_called()

    @pytest.mark.asyncio
    async def test_retries_on_delivery_failure(
        self, notification_service, mock_redis, mock_db, mock_http_client
    ):
        """Should retry up to 2 times on delivery failure (Req 11.4)."""
        mock_redis.get = AsyncMock(return_value=b"0")

        # All attempts fail
        mock_http_client.post = AsyncMock(
            side_effect=NotificationDeliveryError("Connection failed")
        )

        user_id = uuid.uuid4()

        with patch("app.services.notification_service.asyncio.sleep", new_callable=AsyncMock):
            result = await notification_service.send_reminder(
                user_id, "Test reminder"
            )

        assert result is False
        # Should have attempted 3 times (initial + 2 retries)
        assert mock_http_client.post.call_count == 3

    @pytest.mark.asyncio
    async def test_succeeds_on_retry(
        self, notification_service, mock_redis, mock_db, mock_http_client
    ):
        """Should succeed if retry delivers successfully."""
        mock_redis.get = AsyncMock(return_value=b"0")

        # First attempt fails, second succeeds
        mock_response_success = MagicMock()
        mock_response_success.status_code = 200

        mock_http_client.post = AsyncMock(
            side_effect=[
                NotificationDeliveryError("Timeout"),
                mock_response_success,
            ]
        )

        user_id = uuid.uuid4()

        with patch("app.services.notification_service.asyncio.sleep", new_callable=AsyncMock):
            result = await notification_service.send_reminder(
                user_id, "Test reminder"
            )

        assert result is True
        assert mock_http_client.post.call_count == 2


# ---------------------------------------------------------------------------
# Tests: check_post_meeting_suggestions
# ---------------------------------------------------------------------------


class TestCheckPostMeetingSuggestions:
    """Tests for NotificationService.check_post_meeting_suggestions."""

    @pytest.mark.asyncio
    async def test_suggests_for_meeting_over_15_min(
        self, notification_service, mock_redis, mock_db, mock_http_client
    ):
        """Should suggest entry for events ≥15 min with no corresponding entry."""
        mock_redis.get = AsyncMock(return_value=b"0")

        # No existing entries
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_db.execute = AsyncMock(return_value=mock_result)

        # HTTP success
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_http_client.post = AsyncMock(return_value=mock_response)

        user_id = uuid.uuid4()
        now = datetime.now(UTC)

        events = [
            {
                "name": "Sprint Planning",
                "start_time": now - timedelta(minutes=60),
                "end_time": now - timedelta(minutes=15),  # Ended 15 min ago
                "duration_minutes": 45,
            }
        ]

        await notification_service.check_post_meeting_suggestions(user_id, events)

        # Should have sent a suggestion
        mock_db.add.assert_called()

    @pytest.mark.asyncio
    async def test_skips_events_under_15_min(
        self, notification_service, mock_redis, mock_db
    ):
        """Should skip events shorter than 15 minutes."""
        mock_redis.get = AsyncMock(return_value=b"0")

        user_id = uuid.uuid4()
        now = datetime.now(UTC)

        events = [
            {
                "name": "Quick Sync",
                "start_time": now - timedelta(minutes=20),
                "end_time": now - timedelta(minutes=10),
                "duration_minutes": 10,  # Less than 15 min
            }
        ]

        await notification_service.check_post_meeting_suggestions(user_id, events)

        # Should not send any notification
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_events_outside_30_min_window(
        self, notification_service, mock_redis, mock_db
    ):
        """Should skip events that ended more than 30 minutes ago."""
        mock_redis.get = AsyncMock(return_value=b"0")

        user_id = uuid.uuid4()
        now = datetime.now(UTC)

        events = [
            {
                "name": "Morning Standup",
                "start_time": now - timedelta(hours=2),
                "end_time": now - timedelta(minutes=60),  # Ended 60 min ago
                "duration_minutes": 30,
            }
        ]

        await notification_service.check_post_meeting_suggestions(user_id, events)

        # Should not send any notification
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_respects_daily_limit(
        self, notification_service, mock_redis, mock_db
    ):
        """Should discard suggestions when daily limit reached (Req 11.5)."""
        mock_redis.get = AsyncMock(return_value=b"2")  # Limit reached

        user_id = uuid.uuid4()
        now = datetime.now(UTC)

        events = [
            {
                "name": "Team Meeting",
                "start_time": now - timedelta(minutes=60),
                "end_time": now - timedelta(minutes=15),
                "duration_minutes": 45,
            }
        ]

        await notification_service.check_post_meeting_suggestions(user_id, events)

        # Should not send anything
        mock_db.add.assert_not_called()


# ---------------------------------------------------------------------------
# Tests: _is_working_day
# ---------------------------------------------------------------------------


class TestIsWorkingDay:
    """Tests for NotificationService._is_working_day static method."""

    def test_monday_is_working_day(self):
        """Monday should be a working day."""
        # Find next Monday
        today = date.today()
        days_until_monday = (0 - today.weekday()) % 7
        monday = today + timedelta(days=days_until_monday) if today.weekday() != 0 else today
        assert NotificationService._is_working_day(monday) is True

    def test_friday_is_working_day(self):
        """Friday should be a working day."""
        today = date.today()
        days_until_friday = (4 - today.weekday()) % 7
        friday = today + timedelta(days=days_until_friday) if today.weekday() != 4 else today
        assert NotificationService._is_working_day(friday) is True

    def test_saturday_is_not_working_day(self):
        """Saturday should not be a working day."""
        today = date.today()
        days_until_saturday = (5 - today.weekday()) % 7
        saturday = today + timedelta(days=days_until_saturday) if today.weekday() != 5 else today
        assert NotificationService._is_working_day(saturday) is False

    def test_sunday_is_not_working_day(self):
        """Sunday should not be a working day."""
        today = date.today()
        days_until_sunday = (6 - today.weekday()) % 7
        sunday = today + timedelta(days=days_until_sunday) if today.weekday() != 6 else today
        assert NotificationService._is_working_day(sunday) is False
