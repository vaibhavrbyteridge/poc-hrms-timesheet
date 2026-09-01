"""Microsoft Graph Calendar integration service with caching and OAuth handling.

Implements:
- get_events: Retrieve events from MS Graph API for requested date range (max 31 days) (Req 9.1)
- invalidate_cache: Clear cached calendar data for a user
- Redis caching with 10-minute TTL (Req 9.2)
- Return cached data if API unreachable; error if no cache (Req 9.3)
- Retrieve event name, start time, end time, and attendees (Req 9.4)
- Multi-day event splitting into per-day segments bounded by midnight (Req 9.5)
- Error on expired/invalid OAuth token without retry (Req 9.6)
- Empty collection for zero events (Req 9.7)
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from uuid import UUID

import httpx

from app.cache import cache as memory_cache
from app.config import Settings

logger = logging.getLogger("app.services.calendar")

# Cache TTL: 10 minutes (600 seconds)
CACHE_TTL_SECONDS = 600

# MS Graph API request timeout
REQUEST_TIMEOUT_SECONDS = 15

# Maximum date range span in days
MAX_DATE_RANGE_DAYS = 31

# MS Graph calendar events endpoint (overridden by settings.ms_graph_base_url)
MS_GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"


@dataclass
class CalendarEvent:
    """Represents a calendar event (or a per-day segment of a multi-day event).

    Per Req 9.4: event name, start time, end time, and attendees.
    Per Req 9.5: multi-day events are split into per-day segments.
    """

    name: str
    start_time: datetime
    end_time: datetime
    attendees: list[str] = field(default_factory=list)
    is_online_meeting: bool = False
    online_meeting_provider: str = ""

    def to_dict(self) -> dict:
        """Serialize to dictionary for caching and API responses."""
        return {
            "name": self.name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "attendees": self.attendees,
            "is_online_meeting": self.is_online_meeting,
            "online_meeting_provider": self.online_meeting_provider,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CalendarEvent":
        """Deserialize from dictionary."""
        return cls(
            name=data["name"],
            start_time=datetime.fromisoformat(data["start_time"]),
            end_time=datetime.fromisoformat(data["end_time"]),
            attendees=data.get("attendees", []),
            is_online_meeting=data.get("is_online_meeting", False),
            online_meeting_provider=data.get("online_meeting_provider", ""),
        )


class CalendarApiError(Exception):
    """Raised when the MS Graph API is unreachable or returns an error."""

    pass


class CalendarOAuthError(Exception):
    """Raised when the OAuth token is expired or invalid (Req 9.6).

    No retry is attempted; the user must re-authenticate.
    """

    pass


class CalendarDateRangeError(Exception):
    """Raised when the requested date range exceeds 31 days."""

    pass


class CalendarService:
    """Service for Microsoft Graph Calendar integration with Redis caching.

    Key pattern: calendar:{user_id}:{date} with TTL of 600s (10 min).

    The service retrieves events from MS Graph API, caches per-date results,
    and splits multi-day events into per-day segments bounded by midnight.
    If the API is unreachable, cached data is returned if available.
    If the OAuth token is expired/invalid, an error is raised without retry.
    """

    def __init__(
        self,
        settings: Settings,
        redis_client=None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    @property
    def http_client(self) -> httpx.AsyncClient:
        """Lazy-init httpx client if not injected."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS),
            )
        return self._http_client

    def _cache_key(self, user_id: UUID, day: date) -> str:
        """Generate Redis cache key for a user's calendar events on a specific date."""
        return f"calendar:{user_id}:{day.isoformat()}"

    async def get_events(
        self, user_id: UUID, start: date, end: date
    ) -> list[CalendarEvent]:
        """Retrieve calendar events for a user within a date range.

        Checks Redis cache per-date first. For cache misses, fetches from
        MS Graph API. Results are cached per-date with 10-minute TTL.
        Multi-day events are split into per-day segments bounded by midnight.

        Args:
            user_id: The user's UUID.
            start: Start date (inclusive).
            end: End date (inclusive).

        Returns:
            List of CalendarEvent objects (may be empty per Req 9.7).

        Raises:
            CalendarDateRangeError: If date range exceeds 31 days.
            CalendarOAuthError: If OAuth token is expired/invalid (Req 9.6).
            CalendarApiError: If API is unreachable and no cached data is available (Req 9.3).

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7
        """
        # Validate date range (Req 9.1)
        if (end - start).days + 1 > MAX_DATE_RANGE_DAYS:
            raise CalendarDateRangeError(
                f"Date range cannot exceed {MAX_DATE_RANGE_DAYS} days. "
                f"Requested: {(end - start).days + 1} days."
            )

        # Check cache for all requested dates
        all_events: list[CalendarEvent] = []
        uncached_dates: list[date] = []

        current_date = start
        while current_date <= end:
            cached = await self._get_from_cache(user_id, current_date)
            if cached is not None:
                all_events.extend(cached)
            else:
                uncached_dates.append(current_date)
            current_date += timedelta(days=1)

        # If all dates are cached, return immediately
        if not uncached_dates:
            logger.debug("Full cache hit for user=%s, range=%s to %s", user_id, start, end)
            return all_events

        # Fetch from API for uncached dates
        logger.debug(
            "Cache miss for user=%s on %d date(s), fetching from MS Graph API",
            user_id,
            len(uncached_dates),
        )
        try:
            # Fetch the entire range and split into per-day segments
            raw_events = await self._fetch_from_api(user_id, start, end)
            # Split multi-day events into per-day segments (Req 9.5)
            segmented_events = self._split_multi_day_events(raw_events, start, end)

            # Cache per-date results
            for day, day_events in segmented_events.items():
                await self._set_cache(user_id, day, day_events)

            # Build complete result: cached dates + freshly fetched dates
            result: list[CalendarEvent] = []
            current_date = start
            while current_date <= end:
                if current_date in segmented_events:
                    result.extend(segmented_events[current_date])
                else:
                    # This date was previously cached
                    cached = await self._get_from_cache(user_id, current_date)
                    if cached is not None:
                        result.extend(cached)
                current_date += timedelta(days=1)

            return result

        except CalendarOAuthError:
            # OAuth errors are not retried (Req 9.6)
            raise
        except CalendarApiError:
            # API unreachable - try to return whatever cached data we have (Req 9.3)
            if all_events:
                logger.warning(
                    "MS Graph API unavailable for user=%s. Returning partial cached data.",
                    user_id,
                )
                return all_events
            raise

    async def invalidate_cache(self, user_id: UUID) -> None:
        """Clear all cached calendar data for a specific user."""
        pattern = f"calendar:{user_id}:*"
        keys = memory_cache.scan(match=pattern)
        for key in keys:
            memory_cache.delete(key)
        logger.info("Cache invalidated for user=%s", user_id)

    async def _get_from_cache(
        self, user_id: UUID, day: date
    ) -> list[CalendarEvent] | None:
        """Retrieve events for a specific date from in-memory cache."""
        cache_key = self._cache_key(user_id, day)
        try:
            raw = memory_cache.get(cache_key)
            if raw is None:
                return None
            data = json.loads(raw)
            return [CalendarEvent.from_dict(item) for item in data]
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("Failed to deserialize cache for key=%s: %s", cache_key, e)
            return None

    async def _set_cache(
        self, user_id: UUID, day: date, events: list[CalendarEvent]
    ) -> None:
        """Store events for a specific date in cache with 10-minute TTL."""
        cache_key = self._cache_key(user_id, day)
        try:
            data = json.dumps([e.to_dict() for e in events])
            memory_cache.setex(cache_key, CACHE_TTL_SECONDS, data)
        except Exception as e:
            logger.warning("Failed to write cache for key=%s: %s", cache_key, e)

    async def _fetch_from_api(
        self, user_id: UUID, start: date, end: date
    ) -> list[CalendarEvent]:
        """Fetch calendar events from Microsoft Graph API.

        Uses the calendarView endpoint to get events within the date range.

        Args:
            user_id: The user's UUID (used to look up OAuth token).
            start: Start date.
            end: End date.

        Returns:
            List of CalendarEvent objects (raw, before multi-day splitting).

        Raises:
            CalendarOAuthError: If OAuth token is expired/invalid (401).
            CalendarApiError: On connection errors or other API errors.
        """
        graph_base_url = getattr(self.settings, "ms_graph_base_url", MS_GRAPH_BASE_URL)
        is_mock = "localhost" in graph_base_url or "127.0.0.1" in graph_base_url

        # ------------------------------------------------------------------ #
        # REAL Microsoft Graph path (delegated OAuth token per user).
        # This is the default and only path when real Graph is configured.
        # ------------------------------------------------------------------ #
        if not is_mock:
            from app.database.engine import get_async_session
            from app.services.microsoft_auth_service import MicrosoftAuthService
            from app.services.microsoft_graph_service import (
                GraphAuthError,
                GraphApiError,
                MicrosoftGraphService,
            )

            graph = MicrosoftGraphService(settings=self.settings)
            try:
                async with get_async_session() as session:
                    auth = MicrosoftAuthService(
                        settings=self.settings, db=session, graph=graph
                    )
                    token = await auth.load_token(user_id)
                    await session.commit()  # persist any refreshed token
                raw_items = await graph.get_calendar_view(token, start, end)
            except GraphAuthError as e:
                # Never fall back to mock data — surface a clear auth error.
                raise CalendarOAuthError(str(e)) from e
            except GraphApiError as e:
                raise CalendarApiError(str(e)) from e

            return self._parse_response({"value": raw_items})

        # ------------------------------------------------------------------ #
        # MOCK path — retained ONLY for explicit local development against the
        # Teams-replica mock Graph. Never used when real Graph is configured.
        # ------------------------------------------------------------------ #
        logger.warning(
            "CalendarService is using the MOCK Graph endpoint at %s. "
            "This path must not be used with real Microsoft data.",
            graph_base_url,
        )
        url = f"{graph_base_url}/me/events"
        params = {"$top": "100"}
        headers = {
            "Accept": "application/json",
            "Authorization": "Bearer mock-token",
        }

        try:
            response = await self.http_client.get(url, params=params, headers=headers)
        except httpx.TimeoutException as e:
            raise CalendarApiError(f"MS Graph API request timed out: {e}") from e
        except httpx.ConnectError as e:
            raise CalendarApiError(f"Cannot connect to MS Graph API: {e}") from e
        except httpx.RequestError as e:
            raise CalendarApiError(f"MS Graph API request failed: {e}") from e

        if response.status_code == 401:
            raise CalendarOAuthError(
                "OAuth token is expired or invalid. Re-authentication is required."
            )
        if response.status_code != 200:
            raise CalendarApiError(
                f"MS Graph API returned status {response.status_code}: "
                f"{response.text[:200]}"
            )

        return self._parse_response(response.json())

    async def _get_user_token(self, user_id: UUID) -> str:
        """Retrieve the user's MS Graph OAuth token.

        In production, this would decrypt the stored token from the database.
        For now, uses the application-level client credentials or a stored token.

        Args:
            user_id: The user's UUID.

        Returns:
            The access token string.

        Raises:
            CalendarOAuthError: If no valid token is available.
        """
        # In a full implementation, this would:
        # 1. Look up the user's encrypted token from the database
        # 2. Decrypt it
        # 3. Check if it's expired and refresh if possible
        # 4. Return the valid access token
        #
        # For now, we use a placeholder that raises if no token is configured.
        # The actual token retrieval will be wired up when the auth flow is complete.
        from app.database.engine import get_async_session

        try:
            async with get_async_session() as session:
                from app.models.user import User
                from sqlalchemy import select

                result = await session.execute(
                    select(User.ms_graph_token_encrypted).where(User.id == user_id)
                )
                token = result.scalar_one_or_none()
                if not token:
                    raise CalendarOAuthError(
                        "No Microsoft Graph token found for user. "
                        "Re-authentication is required."
                    )
                # In production, decrypt the token here
                return token
        except CalendarOAuthError:
            raise
        except Exception as e:
            logger.error("Failed to retrieve OAuth token for user=%s: %s", user_id, e)
            raise CalendarOAuthError(
                "Failed to retrieve authentication token. "
                "Re-authentication is required."
            ) from e

    def _parse_response(self, data: dict) -> list[CalendarEvent]:
        """Parse MS Graph API calendarView response into CalendarEvent objects.

        Extracts event name (subject), start time, end time, and attendees
        per Req 9.4.

        Args:
            data: The JSON response from MS Graph's calendarView endpoint.

        Returns:
            List of CalendarEvent objects.
        """
        events: list[CalendarEvent] = []
        items = data.get("value", [])

        for item in items:
            name = item.get("subject", "")

            # Parse start and end times
            start_info = item.get("start", {})
            end_info = item.get("end", {})

            start_str = start_info.get("dateTime", "")
            end_str = end_info.get("dateTime", "")

            if not start_str or not end_str:
                continue

            try:
                start_time = datetime.fromisoformat(start_str.rstrip("Z"))
                end_time = datetime.fromisoformat(end_str.rstrip("Z"))
            except (ValueError, TypeError):
                logger.warning("Skipping event with invalid datetime: %s", name)
                continue

            # Extract attendees (email addresses)
            attendees: list[str] = []
            for attendee in item.get("attendees", []):
                email_address = attendee.get("emailAddress", {})
                email = email_address.get("address", "")
                if email:
                    attendees.append(email)

            # Detect online / Teams meetings from Graph event data (Section 4).
            is_online = bool(item.get("isOnlineMeeting")) or bool(
                item.get("onlineMeeting")
            )
            provider = item.get("onlineMeetingProvider", "") or ""

            events.append(
                CalendarEvent(
                    name=name,
                    start_time=start_time,
                    end_time=end_time,
                    attendees=attendees,
                    is_online_meeting=is_online,
                    online_meeting_provider=provider,
                )
            )

        return events

    def _split_multi_day_events(
        self,
        events: list[CalendarEvent],
        range_start: date,
        range_end: date,
    ) -> dict[date, list[CalendarEvent]]:
        """Split multi-day events into per-day segments bounded by midnight.

        Per Req 9.5: When a calendar event spans more than one day, split it
        into segments per calendar day, allocating hours based on actual start
        and end times bounded by midnight of each day.

        Args:
            events: List of raw calendar events (may span multiple days).
            range_start: Start of the requested date range.
            range_end: End of the requested date range.

        Returns:
            Dictionary mapping each date to its list of event segments.
        """
        # Initialize result with empty lists for each date in range
        result: dict[date, list[CalendarEvent]] = {}
        current = range_start
        while current <= range_end:
            result[current] = []
            current += timedelta(days=1)

        for event in events:
            event_start_date = event.start_time.date()
            event_end_date = event.end_time.date()

            # If the event ends exactly at midnight, it belongs to the previous day
            if (
                event.end_time.hour == 0
                and event.end_time.minute == 0
                and event.end_time.second == 0
                and event_end_date > event_start_date
            ):
                event_end_date = event_end_date - timedelta(days=1)

            if event_start_date == event_end_date:
                # Single-day event - no splitting needed
                if event_start_date in result:
                    result[event_start_date].append(event)
            else:
                # Multi-day event - split into per-day segments (Req 9.5)
                current_day = max(event_start_date, range_start)
                last_day = min(event_end_date, range_end)

                while current_day <= last_day:
                    # Determine segment start and end for this day
                    day_start = datetime.combine(current_day, datetime.min.time())
                    day_end = datetime.combine(
                        current_day + timedelta(days=1), datetime.min.time()
                    )

                    # Bound by actual event start/end
                    segment_start = max(event.start_time, day_start)
                    segment_end = min(event.end_time, day_end)

                    # Only add segment if it has positive duration
                    if segment_end > segment_start:
                        segment = CalendarEvent(
                            name=event.name,
                            start_time=segment_start,
                            end_time=segment_end,
                            attendees=event.attendees,
                            is_online_meeting=event.is_online_meeting,
                            online_meeting_provider=event.online_meeting_provider,
                        )
                        if current_day in result:
                            result[current_day].append(segment)

                    current_day += timedelta(days=1)

        return result
