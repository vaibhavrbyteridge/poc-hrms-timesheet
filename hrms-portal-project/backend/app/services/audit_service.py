"""Audit service with immutable logging.

Implements:
- log_action: Record actor_id, action type, timestamp, entry_id, previous/new values
  on every timesheet CUD operation (Req 12.1)
- get_logs: Admin-only log retrieval with date range and user_id filtering,
  pagination at 100 entries per page (Req 12.2)
- Immutability: Reject all modification/deletion attempts on audit entries (Req 12.4)
- 365-day retention policy (Req 12.3)
"""

import logging
import math
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.schemas.audit import AuditFilter
from app.schemas.common import PaginatedResult

logger = logging.getLogger("app.services.audit")

# Type alias for the action enum
AuditAction = Literal["create", "update", "delete"]

# Retention policy: 365 days
RETENTION_DAYS = 365


class AuditImmutabilityError(Exception):
    """Raised when an attempt is made to modify or delete audit log entries."""

    pass


class AuditEntryResponse:
    """Response model for audit log entries returned by get_logs."""

    def __init__(
        self,
        id: UUID,
        actor_id: UUID,
        action: str,
        entry_id: UUID | None,
        previous_values: dict | None,
        new_values: dict | None,
        timestamp: datetime,
    ):
        self.id = id
        self.actor_id = actor_id
        self.action = action
        self.entry_id = entry_id
        self.previous_values = previous_values
        self.new_values = new_values
        self.timestamp = timestamp

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": str(self.id),
            "actor_id": str(self.actor_id),
            "action": self.action,
            "entry_id": str(self.entry_id) if self.entry_id else None,
            "previous_values": self.previous_values,
            "new_values": self.new_values,
            "timestamp": self.timestamp.isoformat(),
        }


class AuditService:
    """Service for immutable audit logging of timesheet operations.

    All CUD operations on timesheet entries produce corresponding audit records.
    Audit records are immutable - any attempt to modify or delete them is rejected.
    Records are retained for a minimum of 365 days.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def log_action(
        self,
        actor_id: UUID,
        action: AuditAction,
        entry_id: UUID | None,
        details: dict,
    ) -> None:
        """Record an audit log entry for a timesheet CUD operation.

        Args:
            actor_id: The user performing the action.
            action: One of "create", "update", or "delete".
            entry_id: The affected timesheet entry ID (None for deletes).
            details: Dictionary with 'previous_values' and/or 'new_values' keys.

        Requirements: 12.1
        """
        audit_entry = AuditLog(
            actor_id=actor_id,
            action=action,
            entry_id=entry_id,
            previous_values=details.get("previous_values"),
            new_values=details.get("new_values"),
            timestamp=datetime.utcnow(),
        )
        self.db.add(audit_entry)
        await self.db.flush()

        logger.info(
            "Audit log recorded: actor=%s action=%s entry=%s",
            actor_id,
            action,
            entry_id,
        )

    async def get_logs(
        self, filters: AuditFilter
    ) -> PaginatedResult:
        """Retrieve paginated audit log entries with optional filtering.

        Supports filtering by date range and user_id. Returns max 100 entries
        per page, sorted by timestamp descending.

        Args:
            filters: AuditFilter with optional start_date, end_date, user_id,
                     page, and page_size parameters.

        Returns:
            PaginatedResult containing audit entries and pagination metadata.

        Requirements: 12.2
        """
        base_conditions = []

        # Date range filtering (on timestamp column)
        if filters.start_date:
            start_dt = datetime.combine(filters.start_date, datetime.min.time())
            base_conditions.append(AuditLog.timestamp >= start_dt)
        if filters.end_date:
            end_dt = datetime.combine(filters.end_date, datetime.max.time())
            base_conditions.append(AuditLog.timestamp <= end_dt)

        # User ID filtering (filters by actor_id)
        if filters.user_id:
            base_conditions.append(AuditLog.actor_id == filters.user_id)

        # Count total matching entries
        count_query = select(func.count()).select_from(AuditLog)
        if base_conditions:
            count_query = count_query.where(and_(*base_conditions))
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Calculate pagination
        page_size = filters.page_size
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (filters.page - 1) * page_size

        # Fetch entries sorted by timestamp descending
        query = select(AuditLog).order_by(AuditLog.timestamp.desc())
        if base_conditions:
            query = query.where(and_(*base_conditions))
        query = query.offset(offset).limit(page_size)

        result = await self.db.execute(query)
        entries = result.scalars().all()

        # Convert to response dictionaries
        items = [
            {
                "id": str(entry.id),
                "actor_id": str(entry.actor_id),
                "action": entry.action,
                "entry_id": str(entry.entry_id) if entry.entry_id else None,
                "previous_values": entry.previous_values,
                "new_values": entry.new_values,
                "timestamp": entry.timestamp.isoformat() if entry.timestamp else None,
            }
            for entry in entries
        ]

        return PaginatedResult(
            items=items,
            total=total,
            page=filters.page,
            pages=total_pages,
        )

    @staticmethod
    def reject_modification() -> None:
        """Reject any attempt to modify or delete audit entries.

        This method enforces the immutability requirement (Req 12.4).
        Always raises AuditImmutabilityError.

        Raises:
            AuditImmutabilityError: Always - audit log entries are immutable.
        """
        raise AuditImmutabilityError(
            "Audit log entries are immutable and cannot be modified or deleted."
        )

    async def apply_retention_policy(self) -> int:
        """Remove audit log entries older than 365 days.

        This is intended to be called by a background scheduler.
        Returns the number of records removed.

        Note: The requirement states a MINIMUM of 365-day retention (Req 12.3).
        Records are only deleted after 365 days have passed.

        Returns:
            Number of records deleted.
        """
        cutoff_date = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
        stmt = delete(AuditLog).where(AuditLog.timestamp < cutoff_date)
        result = await self.db.execute(stmt)
        deleted_count = result.rowcount
        if deleted_count > 0:
            logger.info(
                "Retention policy applied: removed %d audit entries older than %s",
                deleted_count,
                cutoff_date.isoformat(),
            )
        return deleted_count
