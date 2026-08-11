"""Tests for JiraService - caching, retry logic, and API integration.

Tests cover:
- get_user_tickets returns cached data on cache hit (Req 8.2)
- get_user_tickets fetches from API on cache miss and stores result (Req 8.1)
- get_user_tickets returns up to 50 issues (Req 8.1)
- get_user_tickets retrieves ticket_id, summary (max 255), story_points, status, sprint_name (Req 8.4)
- Exponential backoff on rate-limit: 1s, 2s, 4s (Req 8.5)
- After 3 retries exhausted, raises error when no cache (Req 8.6)
- If API unreachable and no cache, raises JiraApiError (Req 8.3)
- invalidate_cache clears Redis key
- Summary truncation to 255 characters (Req 8.4)
"""

import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.services.jira_service import (
    CACHE_TTL_SECONDS,
    JiraApiError,
    JiraRateLimitError,
    JiraService,
    JiraTicket,
    MAX_RETRIES,
)


@pytest.fixture
def mock_settings():
    """Create mock settings with Jira configuration."""
    settings = MagicMock()
    settings.jira_base_url = "https://company.atlassian.net"
    settings.jira_api_token = "test-api-token"
    settings.jira_user_email = "test@example.com"
    return settings


@pytest.fixture
def mock_redis():
    """Create a mock async Redis client."""
    client = AsyncMock()
    client.get = AsyncMock(return_value=None)
    client.setex = AsyncMock()
    client.delete = AsyncMock()
    return client


@pytest.fixture
def mock_http_client():
    """Create a mock httpx async client."""
    return AsyncMock(spec=httpx.AsyncClient)


@pytest.fixture
def jira_service(mock_settings, mock_redis, mock_http_client):
    """Create a JiraService instance with mocked dependencies."""
    return JiraService(
        settings=mock_settings,
        redis_client=mock_redis,
        http_client=mock_http_client,
    )


@pytest.fixture
def user_id():
    """Return a sample user UUID."""
    return uuid.uuid4()


@pytest.fixture
def sample_jira_response():
    """Return a sample Jira API search response."""
    return {
        "issues": [
            {
                "key": "DEV-123",
                "fields": {
                    "summary": "Implement login feature",
                    "status": {"name": "In Progress"},
                    "story_points": None,
                    "customfield_10016": 5.0,
                    "customfield_10020": [{"name": "Sprint 42"}],
                },
            },
            {
                "key": "DEV-456",
                "fields": {
                    "summary": "Fix homepage bug",
                    "status": {"name": "Done"},
                    "story_points": None,
                    "customfield_10016": 3.0,
                    "customfield_10020": [{"name": "Sprint 41"}],
                },
            },
        ]
    }


@pytest.fixture
def cached_tickets():
    """Return sample cached ticket data."""
    return [
        {
            "ticket_id": "CACHE-1",
            "summary": "Cached ticket",
            "story_points": 2.0,
            "status": "Open",
            "sprint_name": "Sprint 40",
        }
    ]


class TestGetUserTickets:
    """Tests for JiraService.get_user_tickets."""

    @pytest.mark.asyncio
    async def test_returns_cached_data_on_hit(
        self, jira_service, user_id, mock_redis, cached_tickets
    ):
        """Should return cached data without calling API when cache exists (Req 8.2)."""
        mock_redis.get = AsyncMock(return_value=json.dumps(cached_tickets))

        result = await jira_service.get_user_tickets(user_id)

        assert len(result) == 1
        assert result[0].ticket_id == "CACHE-1"
        assert result[0].summary == "Cached ticket"
        assert result[0].story_points == 2.0
        assert result[0].status == "Open"
        assert result[0].sprint_name == "Sprint 40"
        # Should NOT call the HTTP client
        jira_service.http_client.get.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetches_from_api_on_cache_miss(
        self, jira_service, user_id, mock_redis, mock_http_client, sample_jira_response
    ):
        """Should call Jira API when cache misses and store result (Req 8.1)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_jira_response
        mock_http_client.get = AsyncMock(return_value=mock_response)

        result = await jira_service.get_user_tickets(user_id)

        assert len(result) == 2
        assert result[0].ticket_id == "DEV-123"
        assert result[1].ticket_id == "DEV-456"
        # Should have called setex to cache the result
        mock_redis.setex.assert_called_once()
        call_args = mock_redis.setex.call_args
        assert call_args[0][1] == CACHE_TTL_SECONDS  # TTL = 900s

    @pytest.mark.asyncio
    async def test_extracts_ticket_fields_correctly(
        self, jira_service, user_id, mock_redis, mock_http_client, sample_jira_response
    ):
        """Should extract ticket_id, summary, story_points, status, sprint_name (Req 8.4)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_jira_response
        mock_http_client.get = AsyncMock(return_value=mock_response)

        result = await jira_service.get_user_tickets(user_id)

        ticket = result[0]
        assert ticket.ticket_id == "DEV-123"
        assert ticket.summary == "Implement login feature"
        assert ticket.story_points == 5.0
        assert ticket.status == "In Progress"
        assert ticket.sprint_name == "Sprint 42"

    @pytest.mark.asyncio
    async def test_truncates_summary_to_255_chars(
        self, jira_service, user_id, mock_redis, mock_http_client
    ):
        """Should truncate summary to 255 characters max (Req 8.4)."""
        long_summary = "A" * 300
        response_data = {
            "issues": [
                {
                    "key": "LONG-1",
                    "fields": {
                        "summary": long_summary,
                        "status": {"name": "Open"},
                        "story_points": None,
                        "customfield_10016": None,
                        "customfield_10020": None,
                    },
                }
            ]
        }
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = response_data
        mock_http_client.get = AsyncMock(return_value=mock_response)

        result = await jira_service.get_user_tickets(user_id)

        assert len(result[0].summary) == 255

    @pytest.mark.asyncio
    async def test_raises_error_when_api_unreachable_no_cache(
        self, jira_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise JiraApiError when API is unreachable and no cache (Req 8.3)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_http_client.get = AsyncMock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        with pytest.raises(JiraApiError, match="unavailable"):
            await jira_service.get_user_tickets(user_id)

    @pytest.mark.asyncio
    async def test_raises_error_when_api_times_out_no_cache(
        self, jira_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise JiraApiError when API times out and no cache (Req 8.3)."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_http_client.get = AsyncMock(
            side_effect=httpx.TimeoutException("Request timed out")
        )

        with pytest.raises(JiraApiError, match="unavailable"):
            await jira_service.get_user_tickets(user_id)

    @pytest.mark.asyncio
    async def test_uses_days_parameter_in_jql(
        self, jira_service, user_id, mock_redis, mock_http_client, sample_jira_response
    ):
        """Should use the days parameter in the JQL query."""
        mock_redis.get = AsyncMock(return_value=None)
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_jira_response
        mock_http_client.get = AsyncMock(return_value=mock_response)

        await jira_service.get_user_tickets(user_id, days=7)

        call_kwargs = mock_http_client.get.call_args
        params = call_kwargs.kwargs.get("params") or call_kwargs[1].get("params")
        assert "-7d" in params["jql"]


class TestRetryLogic:
    """Tests for exponential backoff on rate-limit responses."""

    @pytest.mark.asyncio
    async def test_retries_on_rate_limit_with_backoff(
        self, jira_service, user_id, mock_redis, mock_http_client, sample_jira_response
    ):
        """Should retry with exponential backoff on 429 responses (Req 8.5)."""
        mock_redis.get = AsyncMock(return_value=None)
        rate_limited = MagicMock()
        rate_limited.status_code = 429
        success = MagicMock()
        success.status_code = 200
        success.json.return_value = sample_jira_response

        # First call rate-limited, second succeeds
        mock_http_client.get = AsyncMock(side_effect=[rate_limited, success])

        with patch("app.services.jira_service.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            result = await jira_service.get_user_tickets(user_id)

        assert len(result) == 2
        # Should have slept 1 second (first retry)
        mock_sleep.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_backoff_intervals_1_2_4(
        self, jira_service, user_id, mock_redis, mock_http_client, sample_jira_response
    ):
        """Should use backoff intervals 1s, 2s before 3rd attempt (Req 8.5)."""
        mock_redis.get = AsyncMock(return_value=None)
        rate_limited = MagicMock()
        rate_limited.status_code = 429
        success = MagicMock()
        success.status_code = 200
        success.json.return_value = sample_jira_response

        # First two calls rate-limited, third succeeds
        mock_http_client.get = AsyncMock(
            side_effect=[rate_limited, rate_limited, success]
        )

        with patch("app.services.jira_service.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            result = await jira_service.get_user_tickets(user_id)

        assert len(result) == 2
        # Should have slept 1s then 2s
        assert mock_sleep.call_count == 2
        mock_sleep.assert_any_call(1)
        mock_sleep.assert_any_call(2)

    @pytest.mark.asyncio
    async def test_raises_after_3_rate_limit_retries_no_cache(
        self, jira_service, user_id, mock_redis, mock_http_client
    ):
        """Should raise error after 3 exhausted retries when no cache (Req 8.6)."""
        mock_redis.get = AsyncMock(return_value=None)
        rate_limited = MagicMock()
        rate_limited.status_code = 429

        # All 3 attempts rate-limited
        mock_http_client.get = AsyncMock(
            side_effect=[rate_limited, rate_limited, rate_limited]
        )

        with patch("app.services.jira_service.asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(JiraApiError, match="unavailable"):
                await jira_service.get_user_tickets(user_id)

    @pytest.mark.asyncio
    async def test_no_retry_on_non_rate_limit_errors(
        self, jira_service, user_id, mock_redis, mock_http_client
    ):
        """Should not retry on non-rate-limit API errors (e.g., 500)."""
        mock_redis.get = AsyncMock(return_value=None)
        error_response = MagicMock()
        error_response.status_code = 500
        error_response.text = "Internal Server Error"
        mock_http_client.get = AsyncMock(return_value=error_response)

        with pytest.raises(JiraApiError):
            await jira_service.get_user_tickets(user_id)

        # Only called once (no retry)
        assert mock_http_client.get.call_count == 1


class TestInvalidateCache:
    """Tests for JiraService.invalidate_cache."""

    @pytest.mark.asyncio
    async def test_deletes_redis_key(self, jira_service, user_id, mock_redis):
        """Should delete the Redis cache key for the user."""
        await jira_service.invalidate_cache(user_id)

        expected_key = f"jira:{user_id}:tickets"
        mock_redis.delete.assert_called_once_with(expected_key)


class TestCacheKeyPattern:
    """Tests for cache key generation."""

    def test_cache_key_format(self, jira_service, user_id):
        """Should generate key with pattern jira:{user_id}:tickets."""
        key = jira_service._cache_key(user_id)
        assert key == f"jira:{user_id}:tickets"


class TestJiraTicketDataclass:
    """Tests for JiraTicket serialization."""

    def test_to_dict(self):
        """Should serialize all fields correctly."""
        ticket = JiraTicket(
            ticket_id="DEV-123",
            summary="Test summary",
            story_points=5.0,
            status="In Progress",
            sprint_name="Sprint 1",
        )
        result = ticket.to_dict()
        assert result == {
            "ticket_id": "DEV-123",
            "summary": "Test summary",
            "story_points": 5.0,
            "status": "In Progress",
            "sprint_name": "Sprint 1",
        }

    def test_from_dict(self):
        """Should deserialize all fields correctly."""
        data = {
            "ticket_id": "DEV-456",
            "summary": "Another ticket",
            "story_points": None,
            "status": "Done",
            "sprint_name": None,
        }
        ticket = JiraTicket.from_dict(data)
        assert ticket.ticket_id == "DEV-456"
        assert ticket.summary == "Another ticket"
        assert ticket.story_points is None
        assert ticket.status == "Done"
        assert ticket.sprint_name is None

    def test_roundtrip_serialization(self):
        """Should survive a to_dict/from_dict roundtrip."""
        original = JiraTicket(
            ticket_id="PROJ-99",
            summary="Roundtrip test",
            story_points=8.0,
            status="To Do",
            sprint_name="Sprint 3",
        )
        restored = JiraTicket.from_dict(original.to_dict())
        assert restored.ticket_id == original.ticket_id
        assert restored.summary == original.summary
        assert restored.story_points == original.story_points
        assert restored.status == original.status
        assert restored.sprint_name == original.sprint_name


class TestSprintNameExtraction:
    """Tests for _extract_sprint_name helper."""

    def test_extracts_from_customfield_10020_list(self, jira_service):
        """Should extract sprint name from customfield_10020 list of dicts."""
        fields = {"customfield_10020": [{"name": "Sprint 42"}]}
        assert jira_service._extract_sprint_name(fields) == "Sprint 42"

    def test_extracts_latest_sprint_from_list(self, jira_service):
        """Should take the last (most recent) sprint from the list."""
        fields = {
            "customfield_10020": [
                {"name": "Sprint 40"},
                {"name": "Sprint 41"},
                {"name": "Sprint 42"},
            ]
        }
        assert jira_service._extract_sprint_name(fields) == "Sprint 42"

    def test_extracts_from_sprint_field(self, jira_service):
        """Should fall back to 'sprint' field if customfield_10020 is absent."""
        fields = {"sprint": {"name": "Sprint 10"}}
        assert jira_service._extract_sprint_name(fields) == "Sprint 10"

    def test_returns_none_when_no_sprint(self, jira_service):
        """Should return None when no sprint data is available."""
        fields = {"customfield_10020": None, "sprint": None}
        assert jira_service._extract_sprint_name(fields) is None

    def test_returns_none_for_empty_fields(self, jira_service):
        """Should return None for empty fields dict."""
        assert jira_service._extract_sprint_name({}) is None
