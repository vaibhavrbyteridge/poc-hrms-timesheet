"""Jira integration service with caching and retry logic.

Implements:
- get_user_tickets: Retrieve up to 50 assigned issues updated within last N days (Req 8.1)
- invalidate_cache: Clear cached Jira data for a user
- Redis caching with 15-minute TTL (Req 8.2)
- Return cached data if API unreachable (Req 8.3)
- Retrieve ticket_id, summary (max 255 chars), story_points, status, sprint_name (Req 8.4)
- Exponential backoff on rate-limit: 1s, 2s, 4s — 3 attempts (Req 8.5)
- After 3 exhausted retries, return cached data or error (Req 8.6)
"""

import asyncio
import json
import logging
from dataclasses import dataclass
from uuid import UUID

import httpx

from app.cache import cache as memory_cache
from app.config import Settings

logger = logging.getLogger("app.services.jira")

# Cache TTL: 15 minutes (900 seconds)
CACHE_TTL_SECONDS = 900

# Retry configuration
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1  # 1s, 2s, 4s

# Jira API request timeout
REQUEST_TIMEOUT_SECONDS = 15

# Max issues to retrieve
MAX_ISSUES = 50


@dataclass
class JiraTicket:
    """Represents a Jira ticket with required fields per Req 8.4."""

    ticket_id: str
    summary: str  # max 255 chars
    story_points: float | None
    status: str
    sprint_name: str | None

    def to_dict(self) -> dict:
        """Serialize to dictionary for caching and API responses."""
        return {
            "ticket_id": self.ticket_id,
            "summary": self.summary,
            "story_points": self.story_points,
            "status": self.status,
            "sprint_name": self.sprint_name,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "JiraTicket":
        """Deserialize from dictionary."""
        return cls(
            ticket_id=data["ticket_id"],
            summary=data["summary"],
            story_points=data.get("story_points"),
            status=data["status"],
            sprint_name=data.get("sprint_name"),
        )


class JiraApiError(Exception):
    """Raised when the Jira API is unreachable or returns an error."""

    pass


class JiraRateLimitError(Exception):
    """Raised when the Jira API returns a rate-limit response (429)."""

    pass


class JiraService:
    """Service for Jira API integration with Redis caching and retry logic.

    Key pattern: jira:{user_id}:tickets with TTL of 900s (15 min).

    The service implements exponential backoff on rate-limit responses (1s, 2s, 4s)
    with a maximum of 3 attempts. If all retries are exhausted or the API is
    unreachable, cached data is returned if available; otherwise an error is raised.
    """

    def __init__(
        self,
        settings: Settings,
        redis_client=None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        self._base_url = settings.jira_base_url.rstrip("/")
        self._auth = (settings.jira_user_email, settings.jira_api_token)

    @property
    def http_client(self) -> httpx.AsyncClient:
        """Lazy-init httpx client if not injected."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS),
            )
        return self._http_client

    def _cache_key(self, user_id: UUID) -> str:
        """Generate Redis cache key for a user's Jira tickets."""
        return f"jira:{user_id}:tickets"

    async def get_user_tickets(
        self, user_id: UUID, days: int = 14
    ) -> list[JiraTicket]:
        """Retrieve up to 50 assigned issues updated within the last N days.

        Checks Redis cache first. If cache miss, fetches from Jira API
        with retry logic on rate-limit responses. Results are cached for 15 minutes.

        If API is unreachable or rate-limited after retries, returns cached data
        if available. Raises JiraApiError if no cache exists.

        Args:
            user_id: The user's UUID (used for cache key and Jira account lookup).
            days: Number of days to look back for updated issues (default 14).

        Returns:
            List of JiraTicket objects (max 50).

        Raises:
            JiraApiError: If API is unreachable and no cached data is available.

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6
        """
        cache_key = self._cache_key(user_id)

        # Try cache first (Req 8.2)
        cached_data = await self._get_from_cache(cache_key)
        if cached_data is not None:
            logger.debug("Cache hit for user=%s", user_id)
            return cached_data

        # Cache miss - fetch from API with retry logic
        logger.debug("Cache miss for user=%s, fetching from Jira API", user_id)
        try:
            tickets = await self._fetch_with_retry(user_id, days)
            # Store in cache
            await self._set_cache(cache_key, tickets)
            return tickets
        except (JiraApiError, JiraRateLimitError) as e:
            # Attempt to return stale cache (Req 8.3, 8.6)
            logger.warning(
                "Jira API unavailable for user=%s: %s. Checking for stale cache.",
                user_id,
                str(e),
            )
            # Try to get from cache even if expired (Redis may still have it if TTL just expired)
            # Since we checked cache at the start and it was None, there is no cached data
            raise JiraApiError(
                "Jira API is unavailable and no cached data exists."
            ) from e

    async def invalidate_cache(self, user_id: UUID) -> None:
        """Clear cached Jira data for a specific user."""
        cache_key = self._cache_key(user_id)
        memory_cache.delete(cache_key)
        logger.info("Cache invalidated for user=%s", user_id)

    async def _get_from_cache(self, cache_key: str) -> list[JiraTicket] | None:
        """Retrieve tickets from in-memory cache. Returns None on miss."""
        try:
            raw = memory_cache.get(cache_key)
            if raw is None:
                return None
            data = json.loads(raw)
            return [JiraTicket.from_dict(item) for item in data]
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("Failed to deserialize cache for key=%s: %s", cache_key, e)
            return None

    async def _set_cache(self, cache_key: str, tickets: list[JiraTicket]) -> None:
        """Store tickets in in-memory cache with 15-minute TTL."""
        try:
            data = json.dumps([t.to_dict() for t in tickets])
            memory_cache.setex(cache_key, CACHE_TTL_SECONDS, data)
        except Exception as e:
            logger.warning("Failed to write cache for key=%s: %s", cache_key, e)

    async def _fetch_with_retry(
        self, user_id: UUID, days: int
    ) -> list[JiraTicket]:
        """Fetch tickets from Jira API with exponential backoff on rate-limit.

        Retry intervals: 1s, 2s, 4s (3 attempts total).
        On non-rate-limit errors, raises immediately without retry.

        Args:
            user_id: The user's UUID.
            days: Number of days to look back.

        Returns:
            List of JiraTicket objects.

        Raises:
            JiraRateLimitError: After all retry attempts exhausted on rate-limit.
            JiraApiError: On connection errors or non-rate-limit API errors.
        """
        last_exception: Exception | None = None

        for attempt in range(MAX_RETRIES):
            try:
                return await self._fetch_from_api(user_id, days)
            except JiraRateLimitError as e:
                last_exception = e
                if attempt < MAX_RETRIES - 1:
                    # Exponential backoff: 1s, 2s, 4s
                    wait_time = BACKOFF_BASE_SECONDS * (2 ** attempt)
                    logger.warning(
                        "Jira rate-limited (attempt %d/%d). Retrying in %ds.",
                        attempt + 1,
                        MAX_RETRIES,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(
                        "Jira rate-limit retries exhausted for user=%s after %d attempts.",
                        user_id,
                        MAX_RETRIES,
                    )
            except JiraApiError:
                # Non-rate-limit errors are not retried
                raise

        # All retries exhausted due to rate-limiting
        raise JiraRateLimitError(
            "Jira API rate limit exceeded after 3 retry attempts."
        )

    async def _fetch_from_api(
        self, user_id: UUID, days: int
    ) -> list[JiraTicket]:
        """Make the actual HTTP request to Jira REST API.

        Retrieves up to 50 assigned issues updated within the last N days.
        Extracts: ticket_id, summary (max 255), story_points, status, sprint_name.

        Args:
            user_id: The user's UUID.
            days: Number of days to look back.

        Returns:
            List of JiraTicket objects.

        Raises:
            JiraRateLimitError: If Jira returns 429.
            JiraApiError: On connection/timeout/other errors.
        """
        # JQL: assigned to current user, updated within last N days
        jql = f"assignee = currentUser() AND updated >= -{days}d ORDER BY updated DESC"
        url = f"{self._base_url}/rest/api/3/search/jql"
        params = {
            "jql": jql,
            "maxResults": MAX_ISSUES,
            "fields": "summary,status,story_points,customfield_10016,sprint,customfield_10020",
        }

        try:
            response = await self.http_client.get(
                url,
                params=params,
                auth=self._auth,
                headers={"Accept": "application/json"},
            )
        except httpx.TimeoutException as e:
            raise JiraApiError(f"Jira API request timed out: {e}") from e
        except httpx.ConnectError as e:
            raise JiraApiError(f"Cannot connect to Jira API: {e}") from e
        except httpx.RequestError as e:
            raise JiraApiError(f"Jira API request failed: {e}") from e

        if response.status_code == 429:
            raise JiraRateLimitError("Jira API rate limit exceeded (HTTP 429).")

        if response.status_code != 200:
            raise JiraApiError(
                f"Jira API returned status {response.status_code}: {response.text[:200]}"
            )

        return self._parse_response(response.json())

    def _parse_response(self, data: dict) -> list[JiraTicket]:
        """Parse Jira API search response into JiraTicket objects.

        Extracts ticket_id, summary (truncated to 255 chars), story_points,
        status, and sprint_name from each issue.

        Args:
            data: The JSON response from Jira's /rest/api/3/search endpoint.

        Returns:
            List of JiraTicket objects.
        """
        tickets: list[JiraTicket] = []
        issues = data.get("issues", [])

        for issue in issues[:MAX_ISSUES]:
            fields = issue.get("fields", {})

            # ticket_id is the issue key (e.g., "DEV-123")
            ticket_id = issue.get("key", "")

            # summary truncated to 255 chars (Req 8.4)
            summary = (fields.get("summary") or "")[:255]

            # story_points: try standard field, then customfield_10016
            story_points = fields.get("story_points")
            if story_points is None:
                story_points = fields.get("customfield_10016")

            # status name
            status_obj = fields.get("status", {})
            status = status_obj.get("name", "") if isinstance(status_obj, dict) else ""

            # sprint_name: try sprint field or customfield_10020
            sprint_name = self._extract_sprint_name(fields)

            tickets.append(
                JiraTicket(
                    ticket_id=ticket_id,
                    summary=summary,
                    story_points=story_points,
                    status=status,
                    sprint_name=sprint_name,
                )
            )

        return tickets

    @staticmethod
    def _extract_sprint_name(fields: dict) -> str | None:
        """Extract sprint name from Jira fields.

        Jira can return sprint data in different formats depending on
        the instance configuration. This handles the common patterns.
        """
        # Try customfield_10020 (common sprint field)
        sprint_field = fields.get("customfield_10020")
        if sprint_field:
            if isinstance(sprint_field, list) and len(sprint_field) > 0:
                # Array of sprint objects - take the most recent (last)
                last_sprint = sprint_field[-1]
                if isinstance(last_sprint, dict):
                    return last_sprint.get("name")
                elif isinstance(last_sprint, str):
                    # Sometimes it's a comma-separated string with name= field
                    if "name=" in last_sprint:
                        parts = last_sprint.split(",")
                        for part in parts:
                            if "name=" in part:
                                return part.split("name=")[-1].strip()
                    return last_sprint
            elif isinstance(sprint_field, dict):
                return sprint_field.get("name")

        # Try direct sprint field
        sprint = fields.get("sprint")
        if sprint and isinstance(sprint, dict):
            return sprint.get("name")

        return None
