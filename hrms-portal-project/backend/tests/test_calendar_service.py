"""Tests for CalendarService - caching, OAuth handling, and multi-day event splitting.

Tests cover:
- get_events returns cached data on cache hit (Req 9.2)
- get_events fetches from API on cache miss and stores result (Req 9.1)
- get_events retrieves event name, start time, end time, and attendees (Req 9.4)
- Multi-day event splitting into per-day segments bounded by midnight (Req 9.5)
- Date range limited to max 31 days (Req 9.1)
- Return cached data if API unreachable (Req 9.3)
- Error on expired/invalid OAuth token without retry (Req 9.6)
- Empty collection for zero events (Req 9.7)
- invalidate_cache clears Redis keys
"""

import json
import uuid
from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.services.calendar_service import (
    CACHE_TTL_SECONDS,
    CalendarApiError,
    CalendarDateRangeError,
    CalendarEvent,
    CalendarOAuthError,
    CalendarService,
)


@pytest.fixture
def mock_settings():
    """Create mock settings with MS Graph configuration."""
    settings = MagicMock()
    settings.ms_graph_client_id = "test-client-id"
    settings.ms_graph_client_secret = "test-client-secret"
    settings.ms_graph_tenant_id = "test-tenant-id"
    return settings


@pytest.fixture
def mock_redis():
    """Create a mock async Redis client."""
    client = AsyncMock()
    client.get = AsyncMock(return_value=None)
    client.setex = AsyncMock()
    client.delete = AsyncMock()
    client.scan = AsyncMock(return_value=(0, []))
    return client


@pytest.fixture
def mock_http_client():
    """Create a mock httpx async client."""
    return AsyncMock(spec=httpx.AsyncClient)


@pytest.fixture
def calendar_service(mock_settings, mock_redis, mock_http_client):
    """Create a CalendarService instance with mocked dependencies."""
    return CalendarService(
        settings=mock_settings,
        redis_client=mock_redis,
        http_client=mock_http_client,
    )


@pytest.fixture
def user_id():
    """Return a sample user UUID."""
    return uuid.uuid4()


@pytest.fixture
def sample_graph_response():
    """Return a sample MS Graph calendarView response."""
    return {
        "value": [
            {
                "subject": "Team Standup",
                "start": {"dateTime": "2024-01-15T09:00:00"},
                "end": {"dateTime": "2024-01-15T09:30:00"},
                "attendees": [
                    {"emailAddress": {"address": "alice@example.com"}},
                    {"emailAddress": {"address": "bob@example.com"}},
                ],
            },
            {
                "subject": "Sprint Planning",
                "start": {"dateTime": "2024-01-15T14:00:00"},
                "end": {"dateTime": "2024-01-15T15:30:00"},
                "attendees": [
                    {"emailAddress": {"address": "charlie@example.com"}},
                ],
            },
        ]
    }


@pytest.fixture
def cached_events():
    """Return sample cached event data."""
    return [
        {
            "name": "Cached Meeting",
            "start_time": "2024-01-15T10:00:00",
            "end_time": "2024-01-15T11:00:00",
            "attendees": ["user@example.com"],
        }
    ]


class TestGetEvents:
    """Tests for CalendarService.get_events."""

    @pytest.mark.asyncio
    async def test_returns_cached_data_on_hit(
        self, calendar_service, user_id, mock_redis, cached_events
    ):
        """Should return cached data without calling API when cache exists (Req 9.2)."""
        mock_redis.get = AsyncMock(return_value=json.dumps(cached_events))

        result = await calendar_service.get_events(
            user_id, date(2024, 1, 15), date(2024, 1, 15)
        )

        assert len(result) == 1
        assert result[0].name == "Cached Meeting"
        assert result[0].attendees == ["user@example.com"]
        # Should NOT call the HTTP client
        calendar_service.http_client.get.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetches_from_api_on_cache_miss(
        self, calendar_service, user_id, mock_redis, mock_http_client, sample_graph_response
    ):
        """Should call MS Graph API when cache misses and store result (Req 9.1)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_graph_response
        mock_http_client.get = AsyncMock(return_value=mock_response)

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-access-token"
            result = await calendar_service.get_events(
                user_id, date(2024, 1, 15), date(2024, 1, 15)
            )

        assert len(result) == 2
        assert result[0].name == "Team Standup"
        assert result[1].name == "Sprint Planning"
        # Should have cached the result
        mock_redis.setex.assert_called()

    @pytest.mark.asyncio
    async def test_extracts_event_fields_correctly(
        self, calendar_service, user_id, mock_redis, mock_http_client, sample_graph_response
    ):
        """Should extract name, start_time, end_time, attendees per event (Req 9.4)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_graph_response
        mock_http_client.get = AsyncMock(return_value=mock_response)

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-access-token"
            result = await calendar_service.get_events(
                user_id, date(2024, 1, 15), date(2024, 1, 15)
            )

        event = result[0]
        assert event.name == "Team Standup"
        assert event.start_time == datetime(2024, 1, 15, 9, 0, 0)
        assert event.end_time == datetime(2024, 1, 15, 9, 30, 0)
        assert event.attendees == ["alice@example.com", "bob@example.com"]

    @pytest.mark.asyncio
    async def test_returns_empty_collection_for_zero_events(
        self, calendar_service, user_id, mock_redis, mock_http_client
    ):
        """Should return empty list for zero events, not error (Req 9.7)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"value": []}
        mock_http_client.get = AsyncMock(return_value=mock_response)

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-access-token"
            result = await calendar_service.get_events(
                user_id, date(2024, 1, 15), date(2024, 1, 15)
            )

        assert result == []

    @pytest.mark.asyncio
    async def test_rejects_date_range_exceeding_31_days(
        self, calendar_service, user_id
    ):
        """Should raise CalendarDateRangeError when range exceeds 31 days (Req 9.1)."""
        start = date(2024, 1, 1)
        end = date(2024, 2, 2)  # 33 days

        with pytest.raises(CalendarDateRangeError, match="31"):
            await calendar_service.get_events(user_id, start, end)

    @pytest.mark.asyncio
    async def test_allows_exactly_31_days(
        self, calendar_service, user_id, mock_redis, mock_http_client
    ):
        """Should allow exactly 31 days without error."""
        start = date(2024, 1, 1)
        end = date(2024, 1, 31)  # exactly 31 days

        mock_redis.get = AsyncMock(return_value=json.dumps([]))
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"value": []}
        mock_http_client.get = AsyncMock(return_value=mock_response)

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-access-token"
            # Should not raise
            result = await calendar_service.get_events(user_id, start, end)

        assert result == []


class TestOAuthHandling:
    """Tests for OAuth token expired/invalid handling."""

    @pytest.mark.asyncio
    async def test_raises_oauth_error_on_401(
        self, calendar_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise CalendarOAuthError on 401 response without retry (Req 9.6)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_http_client.get = AsyncMock(return_value=mock_response)

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "expired-token"
            with pytest.raises(CalendarOAuthError, match="[Rr]e-authentication"):
                await calendar_service.get_events(
                    user_id, date(2024, 1, 15), date(2024, 1, 15)
                )

        # Should only call API once (no retry for OAuth errors)
        assert mock_http_client.get.call_count == 1

    @pytest.mark.asyncio
    async def test_raises_oauth_error_when_no_token(
        self, calendar_service, user_id, mock_redis
    ):
        """Should raise CalendarOAuthError when user has no stored token (Req 9.6)."""
        mock_redis.get = AsyncMock(return_value=None)

        with patch.object(
            calendar_service, "_get_user_token", new_callable=AsyncMock
        ) as mock_token:
            mock_token.side_effect = CalendarOAuthError(
                "No Microsoft Graph token found for user."
            )
            with pytest.raises(CalendarOAuthError):
                await calendar_service.get_events(
                    user_id, date(2024, 1, 15), date(2024, 1, 15)
                )


class TestApiUnreachable:
    """Tests for API unreachability fallback."""

    @pytest.mark.asyncio
    async def test_returns_cached_data_when_api_unreachable(
        self, calendar_service, user_id, mock_redis, mock_http_client, cached_events
    ):
        """Should return cached data when API is unreachable (Req 9.3)."""
        # First date is cached, second is not
        call_count = 0

        async def mock_get(key):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return json.dumps(cached_events)
            return None

        mock_redis.get = mock_get
        mock_http_client.get = AsyncMock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-token"
            result = await calendar_service.get_events(
                user_id, date(2024, 1, 15), date(2024, 1, 16)
            )

        # Should return the cached events from the first date
        assert len(result) == 1
        assert result[0].name == "Cached Meeting"

    @pytest.mark.asyncio
    async def test_raises_error_when_api_unreachable_no_cache(
        self, calendar_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise CalendarApiError when API unreachable and no cache (Req 9.3)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_http_client.get = AsyncMock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-token"
            with pytest.raises(CalendarApiError, match="[Cc]onnect"):
                await calendar_service.get_events(
                    user_id, date(2024, 1, 15), date(2024, 1, 15)
                )

    @pytest.mark.asyncio
    async def test_raises_error_when_api_times_out_no_cache(
        self, calendar_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise CalendarApiError when API times out and no cache (Req 9.3)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_http_client.get = AsyncMock(
            side_effect=httpx.TimeoutException("Request timed out")
        )

        with patch.object(calendar_service, "_get_user_token", new_callable=AsyncMock) as mock_token:
            mock_token.return_value = "test-token"
            with pytest.raises(CalendarApiError, match="timed out"):
                await calendar_service.get_events(
                    user_id, date(2024, 1, 15), date(2024, 1, 15)
                )


class TestMultiDayEventSplitting:
    """Tests for multi-day event splitting into per-day segments (Req 9.5)."""

    def test_single_day_event_not_split(self, calendar_service):
        """Single-day events should not be split."""
        events = [
            CalendarEvent(
                name="Standup",
                start_time=datetime(2024, 1, 15, 9, 0),
                end_time=datetime(2024, 1, 15, 9, 30),
                attendees=["alice@example.com"],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 15)
        )

        assert len(result[date(2024, 1, 15)]) == 1
        assert result[date(2024, 1, 15)][0].name == "Standup"
        assert result[date(2024, 1, 15)][0].start_time == datetime(2024, 1, 15, 9, 0)
        assert result[date(2024, 1, 15)][0].end_time == datetime(2024, 1, 15, 9, 30)

    def test_two_day_event_split_at_midnight(self, calendar_service):
        """Two-day event should be split at midnight boundary (Req 9.5)."""
        events = [
            CalendarEvent(
                name="Conference",
                start_time=datetime(2024, 1, 15, 14, 0),
                end_time=datetime(2024, 1, 16, 12, 0),
                attendees=["bob@example.com"],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 16)
        )

        # Day 1: 14:00 to midnight (00:00 next day)
        day1_events = result[date(2024, 1, 15)]
        assert len(day1_events) == 1
        assert day1_events[0].start_time == datetime(2024, 1, 15, 14, 0)
        assert day1_events[0].end_time == datetime(2024, 1, 16, 0, 0)
        assert day1_events[0].name == "Conference"
        assert day1_events[0].attendees == ["bob@example.com"]

        # Day 2: midnight to 12:00
        day2_events = result[date(2024, 1, 16)]
        assert len(day2_events) == 1
        assert day2_events[0].start_time == datetime(2024, 1, 16, 0, 0)
        assert day2_events[0].end_time == datetime(2024, 1, 16, 12, 0)
        assert day2_events[0].name == "Conference"

    def test_three_day_event_split_correctly(self, calendar_service):
        """Three-day event produces three segments (Req 9.5)."""
        events = [
            CalendarEvent(
                name="Training",
                start_time=datetime(2024, 1, 15, 9, 0),
                end_time=datetime(2024, 1, 17, 17, 0),
                attendees=[],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 17)
        )

        # Day 1: 09:00 to midnight
        assert len(result[date(2024, 1, 15)]) == 1
        assert result[date(2024, 1, 15)][0].start_time == datetime(2024, 1, 15, 9, 0)
        assert result[date(2024, 1, 15)][0].end_time == datetime(2024, 1, 16, 0, 0)

        # Day 2: midnight to midnight (full day)
        assert len(result[date(2024, 1, 16)]) == 1
        assert result[date(2024, 1, 16)][0].start_time == datetime(2024, 1, 16, 0, 0)
        assert result[date(2024, 1, 16)][0].end_time == datetime(2024, 1, 17, 0, 0)

        # Day 3: midnight to 17:00
        assert len(result[date(2024, 1, 17)]) == 1
        assert result[date(2024, 1, 17)][0].start_time == datetime(2024, 1, 17, 0, 0)
        assert result[date(2024, 1, 17)][0].end_time == datetime(2024, 1, 17, 17, 0)

    def test_event_outside_range_excluded(self, calendar_service):
        """Events outside the requested date range should be excluded."""
        events = [
            CalendarEvent(
                name="Outside",
                start_time=datetime(2024, 1, 20, 10, 0),
                end_time=datetime(2024, 1, 20, 11, 0),
                attendees=[],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 16)
        )

        assert result[date(2024, 1, 15)] == []
        assert result[date(2024, 1, 16)] == []

    def test_multi_day_event_partially_in_range(self, calendar_service):
        """Multi-day event starting before range should only include in-range segments."""
        events = [
            CalendarEvent(
                name="Long Conference",
                start_time=datetime(2024, 1, 13, 8, 0),
                end_time=datetime(2024, 1, 16, 18, 0),
                attendees=[],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 16)
        )

        # Day 15: midnight to midnight (full day within range)
        assert len(result[date(2024, 1, 15)]) == 1
        assert result[date(2024, 1, 15)][0].start_time == datetime(2024, 1, 15, 0, 0)
        assert result[date(2024, 1, 15)][0].end_time == datetime(2024, 1, 16, 0, 0)

        # Day 16: midnight to 18:00 (event ends within this day)
        assert len(result[date(2024, 1, 16)]) == 1
        assert result[date(2024, 1, 16)][0].start_time == datetime(2024, 1, 16, 0, 0)
        assert result[date(2024, 1, 16)][0].end_time == datetime(2024, 1, 16, 18, 0)

    def test_event_ending_at_midnight_not_extra_day(self, calendar_service):
        """Event ending at exactly midnight should not create segment for next day."""
        events = [
            CalendarEvent(
                name="Evening Event",
                start_time=datetime(2024, 1, 15, 20, 0),
                end_time=datetime(2024, 1, 16, 0, 0),  # ends at midnight
                attendees=[],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 16)
        )

        # Should only appear on day 15
        assert len(result[date(2024, 1, 15)]) == 1
        assert result[date(2024, 1, 15)][0].start_time == datetime(2024, 1, 15, 20, 0)
        assert result[date(2024, 1, 15)][0].end_time == datetime(2024, 1, 16, 0, 0)
        # No segment on day 16
        assert result[date(2024, 1, 16)] == []

    def test_segment_durations_sum_to_total(self, calendar_service):
        """Sum of segment durations should equal total event duration (Req 9.5)."""
        event_start = datetime(2024, 1, 15, 14, 0)
        event_end = datetime(2024, 1, 17, 10, 0)
        total_duration = (event_end - event_start).total_seconds()

        events = [
            CalendarEvent(
                name="Multi-day",
                start_time=event_start,
                end_time=event_end,
                attendees=[],
            )
        ]
        result = calendar_service._split_multi_day_events(
            events, date(2024, 1, 15), date(2024, 1, 17)
        )

        segment_total = 0
        for day_events in result.values():
            for seg in day_events:
                segment_total += (seg.end_time - seg.start_time).total_seconds()

        assert segment_total == total_duration


class TestInvalidateCache:
    """Tests for CalendarService.invalidate_cache."""

    @pytest.mark.asyncio
    async def test_deletes_all_user_cache_keys(
        self, calendar_service, user_id, mock_redis
    ):
        """Should scan and delete all keys matching calendar:{user_id}:*."""
        mock_redis.scan = AsyncMock(
            return_value=(0, [f"calendar:{user_id}:2024-01-15".encode()])
        )
        mock_redis.delete = AsyncMock()

        await calendar_service.invalidate_cache(user_id)

        mock_redis.scan.assert_called()
        mock_redis.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_no_keys_to_delete(
        self, calendar_service, user_id, mock_redis
    ):
        """Should handle case when no cache keys exist for user."""
        mock_redis.scan = AsyncMock(return_value=(0, []))

        await calendar_service.invalidate_cache(user_id)

        mock_redis.delete.assert_not_called()


class TestCacheKeyPattern:
    """Tests for cache key generation."""

    def test_cache_key_format(self, calendar_service, user_id):
        """Should generate key with pattern calendar:{user_id}:{date}."""
        key = calendar_service._cache_key(user_id, date(2024, 1, 15))
        assert key == f"calendar:{user_id}:2024-01-15"


class TestCalendarEventDataclass:
    """Tests for CalendarEvent serialization."""

    def test_to_dict(self):
        """Should serialize all fields correctly."""
        event = CalendarEvent(
            name="Team Meeting",
            start_time=datetime(2024, 1, 15, 10, 0),
            end_time=datetime(2024, 1, 15, 11, 0),
            attendees=["alice@example.com", "bob@example.com"],
        )
        result = event.to_dict()
        assert result == {
            "name": "Team Meeting",
            "start_time": "2024-01-15T10:00:00",
            "end_time": "2024-01-15T11:00:00",
            "attendees": ["alice@example.com", "bob@example.com"],
        }

    def test_from_dict(self):
        """Should deserialize all fields correctly."""
        data = {
            "name": "Standup",
            "start_time": "2024-01-15T09:00:00",
            "end_time": "2024-01-15T09:15:00",
            "attendees": [],
        }
        event = CalendarEvent.from_dict(data)
        assert event.name == "Standup"
        assert event.start_time == datetime(2024, 1, 15, 9, 0)
        assert event.end_time == datetime(2024, 1, 15, 9, 15)
        assert event.attendees == []

    def test_roundtrip_serialization(self):
        """Should survive a to_dict/from_dict roundtrip."""
        original = CalendarEvent(
            name="Workshop",
            start_time=datetime(2024, 1, 15, 13, 30),
            end_time=datetime(2024, 1, 15, 16, 0),
            attendees=["charlie@example.com"],
        )
        restored = CalendarEvent.from_dict(original.to_dict())
        assert restored.name == original.name
        assert restored.start_time == original.start_time
        assert restored.end_time == original.end_time
        assert restored.attendees == original.attendees

    def test_default_attendees_is_empty_list(self):
        """Should default attendees to empty list."""
        event = CalendarEvent(
            name="Solo Work",
            start_time=datetime(2024, 1, 15, 9, 0),
            end_time=datetime(2024, 1, 15, 10, 0),
        )
        assert event.attendees == []
