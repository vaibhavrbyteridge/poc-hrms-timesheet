"""SyncService — orchestrates data-source syncs and records SyncRun history.

Lightweight POC service that wraps existing fetch/upsert logic:
- Jira & Calendar/Teams tasks reuse TaskSyncService fetch + upsert methods.
- Outlook emails are synced into the outlook_emails table from Microsoft Graph.

Every sync is wrapped in a SyncRun row (running -> success/error) so the
connections UI can show status. On error we DO NOT delete existing data; we
record the error and return an error summary (the router still returns 200).
"""

import logging
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.sync_run import SyncRun

logger = logging.getLogger("app.services.sync")


class SyncService:
    """Coordinates external data-source syncs for a single user."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _start_run(self, user_id: UUID, source: str) -> SyncRun:
        """Create and flush a SyncRun row in the 'running' state."""
        run = SyncRun(
            user_id=user_id,
            source=source,
            started_at=datetime.utcnow(),
            status="running",
            records_fetched=0,
            records_created=0,
            records_updated=0,
        )
        self.db.add(run)
        await self.db.flush()
        return run

    @staticmethod
    def _finish_success(run: SyncRun, fetched: int, created: int, updated: int) -> None:
        run.completed_at = datetime.utcnow()
        run.status = "success"
        run.records_fetched = fetched
        run.records_created = created
        run.records_updated = updated

    @staticmethod
    def _finish_error(run: SyncRun, message: str) -> None:
        run.completed_at = datetime.utcnow()
        run.status = "error"
        run.error_message = message[:1000]

    # ------------------------------------------------------------------ #
    # Jira
    # ------------------------------------------------------------------ #
    async def sync_jira(self, user_id: UUID) -> dict:
        """Fetch Jira tickets and upsert them into todo_tasks."""
        from app.services.task_sync_service import TaskSyncService

        run = await self._start_run(user_id, "jira")
        try:
            task_sync = TaskSyncService(self.db)
            tasks = await task_sync._fetch_jira(user_id)
            created = 0
            updated = 0
            for td in tasks:
                was_new = await task_sync._upsert_task(user_id, td)
                if was_new:
                    created += 1
                else:
                    updated += 1
            await self.db.flush()

            fetched = len(tasks)
            self._finish_success(run, fetched, created, updated)
            await self.db.flush()
            return {
                "source": "jira",
                "fetched": fetched,
                "created": created,
                "updated": updated,
                "unchanged": max(fetched - created - updated, 0),
                "status": "success",
            }
        except Exception as e:  # noqa: BLE001
            logger.error("Jira sync failed for user=%s: %s", user_id, e, exc_info=True)
            self._finish_error(run, str(e))
            await self.db.flush()
            return {"source": "jira", "status": "error", "error": str(e)}

    # ------------------------------------------------------------------ #
    # Calendar + Teams (both derive from the Microsoft calendar)
    # ------------------------------------------------------------------ #
    async def sync_calendar(self, user_id: UUID) -> dict:
        """Fetch calendar events + Teams meetings and upsert into todo_tasks."""
        from app.services.task_sync_service import TaskSyncService

        run = await self._start_run(user_id, "calendar")
        try:
            task_sync = TaskSyncService(self.db)
            calendar_tasks = await task_sync._fetch_calendar(user_id)
            teams_tasks = await task_sync._fetch_teams(user_id)
            all_tasks = calendar_tasks + teams_tasks

            created = 0
            updated = 0
            for td in all_tasks:
                was_new = await task_sync._upsert_task(user_id, td)
                if was_new:
                    created += 1
                else:
                    updated += 1
            await self.db.flush()

            fetched = len(all_tasks)
            self._finish_success(run, fetched, created, updated)
            await self.db.flush()
            return {
                "source": "calendar",
                "fetched": fetched,
                "created": created,
                "updated": updated,
                "unchanged": max(fetched - created - updated, 0),
                "status": "success",
            }
        except Exception as e:  # noqa: BLE001
            logger.error("Calendar sync failed for user=%s: %s", user_id, e, exc_info=True)
            self._finish_error(run, str(e))
            await self.db.flush()
            return {"source": "calendar", "status": "error", "error": str(e)}

    # ------------------------------------------------------------------ #
    # Outlook emails
    # ------------------------------------------------------------------ #
    async def sync_outlook(self, user_id: UUID, weekly: bool = False) -> dict:
        """Fetch Outlook messages from Microsoft Graph into outlook_emails."""
        from app.models.outlook_email import OutlookEmail
        from app.services.microsoft_auth_service import MicrosoftAuthService
        from app.services.microsoft_graph_service import (
            GraphAuthError,
            GraphNotConnectedError,
        )

        settings = get_settings()
        run = await self._start_run(user_id, "outlook")

        # Load Microsoft token (surface a clean "not connected" error).
        try:
            auth_service = MicrosoftAuthService(settings=settings, db=self.db)
            token = await auth_service.load_token(user_id)
        except (GraphNotConnectedError, GraphAuthError) as e:
            logger.info("Outlook sync skipped for user=%s: %s", user_id, e)
            self._finish_error(run, "Microsoft not connected")
            await self.db.flush()
            return {
                "source": "outlook",
                "status": "error",
                "error": "Microsoft not connected",
            }

        try:
            end = date.today()
            start = end - timedelta(days=7) if weekly else end

            graph = auth_service.graph
            messages = await graph.get_messages(token, start, end, top=50)

            created = 0
            updated = 0
            for msg in messages:
                was_new = await self._upsert_email(user_id, msg)
                if was_new:
                    created += 1
                else:
                    updated += 1
            await self.db.flush()

            fetched = len(messages)
            self._finish_success(run, fetched, created, updated)
            await self.db.flush()
            return {
                "source": "outlook",
                "fetched": fetched,
                "created": created,
                "updated": updated,
                "unchanged": max(fetched - created - updated, 0),
                "status": "success",
            }
        except Exception as e:  # noqa: BLE001
            logger.error("Outlook sync failed for user=%s: %s", user_id, e, exc_info=True)
            self._finish_error(run, str(e))
            await self.db.flush()
            return {"source": "outlook", "status": "error", "error": str(e)}

    # ------------------------------------------------------------------ #
    # Aggregate — pull everything in one shot ("Fetch Data")
    # ------------------------------------------------------------------ #
    async def sync_all(self, user_id: UUID) -> dict:
        """Run Jira, Calendar/Teams, and Outlook syncs and aggregate results.

        Each sub-sync captures its own errors, so one failing source does not
        fail the whole operation. todo_created counts new todo_tasks rows
        (Jira + Calendar; Outlook feeds emails, not todo_tasks).
        """
        jira = await self.sync_jira(user_id)
        calendar = await self.sync_calendar(user_id)
        outlook = await self.sync_outlook(user_id)

        todo_created = (jira.get("created") or 0) + (calendar.get("created") or 0)

        return {
            "jira": jira,
            "calendar": calendar,
            "outlook": outlook,
            "todo_created": todo_created,
            "status": "success",
        }

    async def _upsert_email(self, user_id: UUID, msg: dict) -> bool:
        """Upsert a single Graph message into outlook_emails. Returns True if new."""
        from app.models.outlook_email import OutlookEmail

        external_id = msg.get("id")
        if not external_id:
            return False

        sender = (msg.get("from") or {}).get("emailAddress") or {}
        sender_email = sender.get("address")
        sender_name = sender.get("name")
        subject = msg.get("subject")
        body = (msg.get("body") or {}).get("content") or msg.get("bodyPreview")
        received_at = self._parse_dt(msg.get("receivedDateTime"))
        is_read = bool(msg.get("isRead", False))
        importance = msg.get("importance")
        has_attachments = bool(msg.get("hasAttachments", False))

        stmt = select(OutlookEmail).where(
            and_(
                OutlookEmail.user_id == user_id,
                OutlookEmail.external_id == external_id,
            )
        )
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        now = datetime.utcnow()
        if existing:
            existing.sender_email = sender_email
            existing.sender_name = sender_name
            existing.subject = subject
            existing.body = body
            existing.received_at = received_at
            existing.is_read = is_read
            existing.importance = importance
            existing.has_attachments = has_attachments
            existing.raw_data = msg
            existing.fetched_at = now
            existing.updated_at = now
            return False

        self.db.add(
            OutlookEmail(
                user_id=user_id,
                external_id=external_id,
                sender_email=sender_email,
                sender_name=sender_name,
                subject=subject,
                body=body,
                received_at=received_at,
                is_read=is_read,
                importance=importance,
                has_attachments=has_attachments,
                raw_data=msg,
                fetched_at=now,
            )
        )
        return True

    @staticmethod
    def _parse_dt(value):
        """Parse a Graph ISO datetime (strip trailing Z) into a naive datetime."""
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except (ValueError, TypeError, AttributeError):
            return None
