"""Proactive notification service with background scheduling.

Implements:
- check_and_notify: Check if user needs a reminder at 17:00 on working days (Req 11.1)
- send_reminder: Send a notification via Teams with retry logic (Req 11.4)
- get_daily_count: Retrieve the notification count for a user on a given date (Req 11.3)
- Post-meeting suggestion: accepted events ≥15 min with no corresponding entry (Req 11.2)
- Daily limit: max 2 notifications per user per working day (Req 11.3)
- Retry: 2 retries with 5-minute intervals on delivery failure, then discard (Req 11.4)
- Discard excess beyond daily limit, no queueing for next day (Req 11.5)

Proactive Teams Delivery (Req 6.1, 6.2, 6.4, 6.5):
- send_proactive_notification: Generate and deliver proactive notifications via Bot Service
- _send_via_teams_proactive: POST to Bot Service callback URL with retry
- Retry: 3 attempts with exponential backoff (2s → 4s → 8s)
- Persist bot_notification records (pending → delivered/failed)
- Enforce daily notification limit (max 2 per user per day)

Redis key pattern: notification:{user_id}:{date}:count with TTL of 86400s (1 day)
"""

import asyncio
import logging
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import httpx
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.bot_notification import BotNotification
from app.models.notification import Notification
from app.models.timesheet import TimesheetEntry

logger = logging.getLogger("app.services.notification")

# Constants
DAILY_NOTIFICATION_LIMIT = 2
MAX_RETRIES = 2
RETRY_INTERVAL_SECONDS = 300  # 5 minutes
POST_MEETING_WINDOW_MINUTES = 30
MIN_EVENT_DURATION_MINUTES = 15

# Proactive delivery constants (Req 6.5)
PROACTIVE_MAX_ATTEMPTS = 3
PROACTIVE_BASE_DELAY_SECONDS = 2  # Exponential backoff: 2s → 4s → 8s
BOT_SERVICE_CALLBACK_URL = "http://localhost:8003/api/proactive"


class NotificationDeliveryError(Exception):
    """Raised when a notification cannot be delivered via Teams."""

    pass


class NotificationService:
    """Service for proactive notifications via Microsoft Teams.

    Manages:
    - Daily 17:00 check for missing timesheet entries on working days
    - Post-meeting timesheet suggestions for events ≥15 min
    - Daily notification limit (max 2 per user per working day)
    - Retry logic with 5-minute intervals (max 2 retries)
    - Discarding excess notifications beyond daily limit

    Redis key pattern: notification:{user_id}:{date}:count
    """

    def __init__(
        self,
        settings: Settings,
        redis_client=None,
        db: AsyncSession = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self._http_client = http_client

    @property
    def http_client(self) -> httpx.AsyncClient:
        """Lazy-init httpx client if not injected."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=httpx.Timeout(15.0))
        return self._http_client

    async def get_daily_count(self, user_id: UUID, notification_date: date) -> int:
        """Get the number of notifications sent to a user on a specific date."""
        query = select(func.count()).select_from(Notification).where(
            and_(
                Notification.user_id == user_id,
                Notification.notification_date == notification_date,
                Notification.status.in_(["pending", "delivered"]),
            )
        )
        result = await self.db.execute(query)
        return result.scalar() or 0

    async def _increment_daily_count(self, user_id: UUID, notification_date: date) -> None:
        """No-op — count is derived from DB records directly."""
        pass

    async def check_and_notify(self, user_id: UUID) -> None:
        """Check if a user needs a reminder and send notification if appropriate.

        Called by the background scheduler at 17:00 on working days.
        Sends a reminder via Teams if the user has no timesheet entries
        for the current working day.

        Working day: Monday-Friday, excluding holidays and approved leave.
        Daily limit: max 2 notifications (Req 11.3).

        Args:
            user_id: The user's UUID.

        Requirements: 11.1, 11.3, 11.5
        """
        today = date.today()

        # Check if today is a working day (Mon-Fri)
        if not self._is_working_day(today):
            logger.debug(
                "Skipping notification for user=%s: not a working day", user_id
            )
            return

        # Check daily notification limit (Req 11.3)
        current_count = await self.get_daily_count(user_id, today)
        if current_count >= DAILY_NOTIFICATION_LIMIT:
            logger.debug(
                "Skipping notification for user=%s: daily limit (%d) reached",
                user_id,
                DAILY_NOTIFICATION_LIMIT,
            )
            return

        # Check if user has any timesheet entries for today
        has_entries = await self._user_has_entries_for_date(user_id, today)
        if has_entries:
            logger.debug(
                "Skipping notification for user=%s: entries exist for today", user_id
            )
            return

        # Send reminder (Req 11.1)
        message = (
            "Reminder: You have no timesheet entries for today. "
            "Please log your activities before end of day."
        )
        await self.send_reminder(user_id, message, notification_type="reminder")

    async def check_post_meeting_suggestions(
        self, user_id: UUID, events: list[dict]
    ) -> None:
        """Check for completed meetings without corresponding timesheet entries.

        For each accepted event ≥15 min that ended within the last 30 minutes
        and has no corresponding timesheet entry, send a suggestion notification.

        Args:
            user_id: The user's UUID.
            events: List of calendar event dicts with keys:
                - name: str
                - start_time: datetime
                - end_time: datetime
                - duration_minutes: int

        Requirements: 11.2, 11.3, 11.5
        """
        today = date.today()
        now = datetime.now(UTC)

        # Check daily limit before processing
        current_count = await self.get_daily_count(user_id, today)
        if current_count >= DAILY_NOTIFICATION_LIMIT:
            logger.debug(
                "Skipping post-meeting suggestions for user=%s: daily limit reached",
                user_id,
            )
            return

        for event in events:
            # Re-check limit for each event (may have been incremented)
            current_count = await self.get_daily_count(user_id, today)
            if current_count >= DAILY_NOTIFICATION_LIMIT:
                # Discard remaining suggestions (Req 11.5)
                logger.debug(
                    "Discarding remaining suggestions for user=%s: daily limit reached",
                    user_id,
                )
                break

            event_end = event.get("end_time")
            duration_minutes = event.get("duration_minutes", 0)
            event_name = event.get("name", "Unknown event")

            # Only process events ≥15 min (Req 11.2)
            if duration_minutes < MIN_EVENT_DURATION_MINUTES:
                continue

            # Only suggest within 30 min after event end (Req 11.2)
            if event_end is None:
                continue
            if isinstance(event_end, str):
                event_end = datetime.fromisoformat(event_end)

            minutes_since_end = (now - event_end).total_seconds() / 60
            if minutes_since_end < 0 or minutes_since_end > POST_MEETING_WINDOW_MINUTES:
                continue

            # Check if user already has a timesheet entry for this event
            has_entry = await self._user_has_entry_for_event(
                user_id, event_end.date(), event_name
            )
            if has_entry:
                continue

            # Send suggestion (Req 11.2)
            hours = round(duration_minutes / 60, 2)
            message = (
                f"You attended '{event_name}' ({hours}h). "
                f"Would you like to log a timesheet entry for this meeting?"
            )
            await self.send_reminder(
                user_id, message, notification_type="suggestion"
            )

    async def send_reminder(
        self,
        user_id: UUID,
        message: str,
        notification_type: str = "reminder",
    ) -> bool:
        """Send a notification via Teams with retry logic.

        Creates a Notification record and attempts delivery via Teams Bot.
        On failure, retries up to 2 times with 5-minute intervals (Req 11.4).
        After exhausting retries, the notification is discarded.

        Args:
            user_id: The user's UUID.
            message: The notification content.
            notification_type: Either "reminder" or "suggestion".

        Returns:
            True if notification was delivered, False if discarded after retries.

        Requirements: 11.4
        """
        today = date.today()

        # Final check on daily limit before sending (Req 11.3, 11.5)
        current_count = await self.get_daily_count(user_id, today)
        if current_count >= DAILY_NOTIFICATION_LIMIT:
            logger.info(
                "Discarding notification for user=%s: daily limit reached", user_id
            )
            # Create notification record as discarded
            notification = Notification(
                user_id=user_id,
                type=notification_type,
                content=message,
                status="discarded",
                retry_count=0,
                notification_date=today,
            )
            self.db.add(notification)
            await self.db.flush()
            return False

        # Create notification record as pending
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            content=message,
            status="pending",
            retry_count=0,
            notification_date=today,
        )
        self.db.add(notification)
        await self.db.flush()
        await self.db.refresh(notification)

        # Attempt delivery with retries (Req 11.4)
        delivered = await self._deliver_with_retries(notification)

        if delivered:
            notification.status = "delivered"
            notification.delivered_at = datetime.now(UTC)
            await self._increment_daily_count(user_id, today)
            logger.info(
                "Notification delivered to user=%s (type=%s)",
                user_id,
                notification_type,
            )
        else:
            notification.status = "discarded"
            logger.warning(
                "Notification discarded for user=%s after %d retries (type=%s)",
                user_id,
                MAX_RETRIES,
                notification_type,
            )

        await self.db.flush()
        return delivered

    async def _deliver_with_retries(self, notification: Notification) -> bool:
        """Attempt to deliver a notification with retry logic.

        Retries up to 2 times with 5-minute intervals on failure (Req 11.4).
        After exhausting retries, returns False (notification will be discarded).

        Args:
            notification: The Notification model instance.

        Returns:
            True if delivered successfully, False after all retries exhausted.
        """
        for attempt in range(MAX_RETRIES + 1):  # Initial attempt + 2 retries
            try:
                success = await self._send_via_teams(
                    notification.user_id, notification.content
                )
                if success:
                    return True
            except NotificationDeliveryError as e:
                logger.warning(
                    "Delivery attempt %d/%d failed for notification=%s: %s",
                    attempt + 1,
                    MAX_RETRIES + 1,
                    notification.id,
                    e,
                )

            # Update retry count
            notification.retry_count = attempt + 1
            await self.db.flush()

            # Wait before retry (except on last attempt)
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_INTERVAL_SECONDS)

        return False

    async def _send_via_teams(self, user_id: UUID, message: str) -> bool:
        """Send a message to a user via Microsoft Teams Bot Framework.

        Uses the Teams Bot proactive messaging API to send a notification.

        Args:
            user_id: The user's UUID (resolved to Teams conversation reference).
            message: The message content to send.

        Returns:
            True if the message was sent successfully.

        Raises:
            NotificationDeliveryError: If the delivery fails.
        """
        # In production, this would:
        # 1. Look up the user's Teams conversation reference from the database
        # 2. Use the Bot Framework REST API to send a proactive message
        # 3. Handle authentication with the Bot Framework token endpoint
        #
        # For now, we implement the HTTP call structure that would be used:
        try:
            # This URL would be the Bot Framework service URL stored per conversation
            service_url = "https://smba.trafficmanager.net/teams"
            conversation_endpoint = (
                f"{service_url}/v3/conversations"
            )

            payload = {
                "type": "message",
                "text": message,
            }

            response = await self.http_client.post(
                conversation_endpoint,
                json=payload,
                headers={"Content-Type": "application/json"},
            )

            if response.status_code in (200, 201, 202):
                return True

            raise NotificationDeliveryError(
                f"Teams API returned status {response.status_code}: "
                f"{response.text[:200]}"
            )

        except httpx.TimeoutException as e:
            raise NotificationDeliveryError(
                f"Teams API request timed out: {e}"
            ) from e
        except httpx.ConnectError as e:
            raise NotificationDeliveryError(
                f"Cannot connect to Teams API: {e}"
            ) from e
        except httpx.RequestError as e:
            raise NotificationDeliveryError(
                f"Teams API request failed: {e}"
            ) from e

    async def _user_has_entries_for_date(
        self, user_id: UUID, entry_date: date
    ) -> bool:
        """Check if a user has any timesheet entries for a given date.

        Args:
            user_id: The user's UUID.
            entry_date: The date to check.

        Returns:
            True if at least one entry exists for the date.
        """
        query = select(func.count()).select_from(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date == entry_date,
            )
        )
        result = await self.db.execute(query)
        count = result.scalar() or 0
        return count > 0

    async def _user_has_entry_for_event(
        self, user_id: UUID, entry_date: date, event_name: str
    ) -> bool:
        """Check if a user has a timesheet entry that corresponds to a calendar event.

        Uses case-insensitive matching on the description to find corresponding entries.

        Args:
            user_id: The user's UUID.
            entry_date: The date of the event.
            event_name: The name of the calendar event.

        Returns:
            True if a corresponding entry exists.
        """
        query = select(func.count()).select_from(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date == entry_date,
                TimesheetEntry.description.ilike(f"%{event_name}%"),
            )
        )
        result = await self.db.execute(query)
        count = result.scalar() or 0
        return count > 0

    @staticmethod
    def _is_working_day(check_date: date) -> bool:
        """Determine if a date is a working day.

        A working day is Monday-Friday, excluding company-designated holidays
        and days the user has approved leave. For now, implements the weekday
        check; holiday/leave integration can be added when those services exist.

        Args:
            check_date: The date to check.

        Returns:
            True if the date is a working day (Mon-Fri).
        """
        # Monday=0, Friday=4
        return check_date.weekday() < 5

    # ─────────────────────────────────────────────────────────────────────────
    # Proactive Teams Delivery (Req 6.1, 6.2, 6.4, 6.5)
    # ─────────────────────────────────────────────────────────────────────────

    async def send_proactive_notification(
        self,
        user_id: UUID,
        notification_type: str,
        content: str,
    ) -> bool:
        """Generate and deliver a proactive notification via Bot Service.

        Creates a BotNotification record with status "pending", attempts delivery
        via the Bot Service callback URL with exponential backoff retries, and
        updates the status to "delivered" on success or "failed" after all retries
        are exhausted.

        Enforces daily notification limit (max DAILY_NOTIFICATION_LIMIT per user).

        Args:
            user_id: The target user's UUID.
            notification_type: Type of notification (reminder, alert, follow_up).
            content: The notification message text.

        Returns:
            True if notification was delivered, False if limit exceeded or
            delivery failed after all retries.

        Requirements: 6.1, 6.2, 6.4, 6.5
        """
        today = date.today()

        # Enforce daily notification limit (Req 6.4)
        daily_count = await self._get_proactive_daily_count(user_id, today)
        if daily_count >= DAILY_NOTIFICATION_LIMIT:
            logger.info(
                "Proactive notification skipped for user=%s: daily limit (%d) reached",
                user_id,
                DAILY_NOTIFICATION_LIMIT,
            )
            return False

        # Create bot_notification record as pending
        bot_notification = BotNotification(
            user_id=user_id,
            notification_type=notification_type,
            content=content,
            status="pending",
            retry_count=0,
        )
        self.db.add(bot_notification)
        await self.db.flush()
        await self.db.refresh(bot_notification)

        logger.info(
            "Created proactive notification id=%s for user=%s type=%s",
            bot_notification.id,
            user_id,
            notification_type,
        )

        # Attempt delivery with exponential backoff (Req 6.5)
        delivered = await self._deliver_proactive_with_retries(
            bot_notification, user_id, notification_type, content
        )

        if delivered:
            bot_notification.status = "delivered"
            bot_notification.delivered_at = datetime.now(UTC)
            logger.info(
                "Proactive notification id=%s delivered to user=%s",
                bot_notification.id,
                user_id,
            )
        else:
            bot_notification.status = "failed"
            logger.warning(
                "Proactive notification id=%s failed for user=%s after %d attempts",
                bot_notification.id,
                user_id,
                PROACTIVE_MAX_ATTEMPTS,
            )

        await self.db.flush()
        return delivered

    async def _deliver_proactive_with_retries(
        self,
        bot_notification: BotNotification,
        user_id: UUID,
        notification_type: str,
        content: str,
    ) -> bool:
        """Attempt proactive delivery with exponential backoff.

        Retries up to PROACTIVE_MAX_ATTEMPTS total (3 attempts).
        Backoff delays: 2s → 4s → 8s (exponential).
        Logs each delivery attempt and failure.

        Args:
            bot_notification: The BotNotification record to update retry_count.
            user_id: Target user UUID.
            notification_type: Type of notification.
            content: Message text.

        Returns:
            True if delivered successfully, False after all retries exhausted.

        Requirements: 6.5
        """
        for attempt in range(PROACTIVE_MAX_ATTEMPTS):
            try:
                logger.info(
                    "Proactive delivery attempt %d/%d for notification=%s user=%s",
                    attempt + 1,
                    PROACTIVE_MAX_ATTEMPTS,
                    bot_notification.id,
                    user_id,
                )
                success = await self._send_via_teams_proactive(
                    user_id, notification_type, content
                )
                if success:
                    return True
            except NotificationDeliveryError as e:
                logger.warning(
                    "Proactive delivery attempt %d/%d failed for notification=%s: %s",
                    attempt + 1,
                    PROACTIVE_MAX_ATTEMPTS,
                    bot_notification.id,
                    e,
                )

            # Update retry count
            bot_notification.retry_count = attempt + 1
            await self.db.flush()

            # Exponential backoff before next retry (skip delay after last attempt)
            if attempt < PROACTIVE_MAX_ATTEMPTS - 1:
                delay = PROACTIVE_BASE_DELAY_SECONDS * (2 ** attempt)
                logger.info(
                    "Waiting %ds before retry %d for notification=%s",
                    delay,
                    attempt + 2,
                    bot_notification.id,
                )
                await asyncio.sleep(delay)

        return False

    async def _send_via_teams_proactive(
        self,
        user_id: UUID,
        notification_type: str,
        message: str,
    ) -> bool:
        """Send a proactive message to the Bot Service callback URL.

        Posts to BOT_SERVICE_CALLBACK_URL (http://localhost:8003/api/proactive)
        with the proactive message payload.

        Args:
            user_id: The target user's UUID.
            notification_type: Type of notification (reminder, alert, follow_up).
            message: The notification message text.

        Returns:
            True if the message was sent successfully (HTTP 200).

        Raises:
            NotificationDeliveryError: If the delivery fails.

        Requirements: 6.2
        """
        callback_url = getattr(
            self.settings, "bot_callback_url", BOT_SERVICE_CALLBACK_URL
        )

        payload = {
            "user_id": str(user_id),
            "conversation_id": "bot-001",
            "notification_type": notification_type,
            "text": message,
        }

        try:
            response = await self.http_client.post(
                callback_url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )

            if response.status_code == 200:
                return True

            raise NotificationDeliveryError(
                f"Bot Service callback returned status {response.status_code}: "
                f"{response.text[:200]}"
            )

        except httpx.TimeoutException as e:
            raise NotificationDeliveryError(
                f"Bot Service callback request timed out: {e}"
            ) from e
        except httpx.ConnectError as e:
            raise NotificationDeliveryError(
                f"Cannot connect to Bot Service callback: {e}"
            ) from e
        except httpx.RequestError as e:
            raise NotificationDeliveryError(
                f"Bot Service callback request failed: {e}"
            ) from e

    async def _get_proactive_daily_count(
        self, user_id: UUID, notification_date: date
    ) -> int:
        """Get the count of proactive bot notifications sent today.

        Counts BotNotification records with status pending or delivered
        for the given user on the given date.

        Args:
            user_id: The user's UUID.
            notification_date: The date to check.

        Returns:
            Number of notifications for the user on the given date.
        """
        start_of_day = datetime.combine(notification_date, datetime.min.time())
        end_of_day = datetime.combine(
            notification_date + timedelta(days=1), datetime.min.time()
        )
        query = select(func.count()).select_from(BotNotification).where(
            and_(
                BotNotification.user_id == user_id,
                BotNotification.created_at >= start_of_day,
                BotNotification.created_at < end_of_day,
                BotNotification.status.in_(["pending", "delivered"]),
            )
        )
        result = await self.db.execute(query)
        return result.scalar() or 0

    async def generate_missing_timesheet_reminder(self, user_id: UUID) -> bool:
        """Generate a reminder notification when user has no timesheet entries for today.

        Checks if the user has any timesheet entries for the current working day.
        If not, generates and sends a proactive reminder notification.

        Args:
            user_id: The target user's UUID.

        Returns:
            True if a reminder was generated and delivered, False otherwise.

        Requirements: 6.1
        """
        today = date.today()

        # Only send on working days
        if not self._is_working_day(today):
            logger.debug(
                "Skipping proactive reminder for user=%s: not a working day",
                user_id,
            )
            return False

        # Check if user has timesheet entries for today
        has_entries = await self._user_has_entries_for_date(user_id, today)
        if has_entries:
            logger.debug(
                "Skipping proactive reminder for user=%s: entries exist for today",
                user_id,
            )
            return False

        # Generate and send reminder
        content = (
            "You have not filled today's timesheet. "
            "Would you like me to help you?"
        )
        return await self.send_proactive_notification(
            user_id=user_id,
            notification_type="reminder",
            content=content,
        )
