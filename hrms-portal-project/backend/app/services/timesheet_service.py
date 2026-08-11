"""Timesheet service with CRUD operations.

Implements:
- Create, read, update, delete for timesheet entries (Req 3.1, 5.1, 5.2)
- Ownership validation: 403 for cross-user attempts (Req 5.3)
- Approved entry immutability: 409 for modification of approved entries (Req 5.6)
- Pagination: max 50 entries/page, descending by created_at (Req 4.1)
- Date range filtering: inclusive, max 365 days (Req 4.2)
- Case-insensitive search in description and jira_ref (Req 4.3)
- Entry validation delegated to Pydantic schemas (Req 3.2, 3.3, 3.4, 3.6, 3.7)
"""

import logging
import math
from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.timesheet import TimesheetEntry
from app.schemas.common import PaginatedResult
from app.schemas.timesheet import (
    TimesheetCreate,
    TimesheetFilter,
    TimesheetResponse,
    TimesheetUpdate,
)

logger = logging.getLogger("app.services.timesheet")


class OwnershipError(Exception):
    """Raised when a user tries to modify/delete another user's entry."""

    pass


class ApprovedEntryError(Exception):
    """Raised when a user tries to modify/delete an approved entry."""

    pass


class EntryNotFoundError(Exception):
    """Raised when a timesheet entry is not found."""

    pass


class TimesheetService:
    """Service handling timesheet CRUD operations with business rule enforcement."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_entry(
        self, user_id: UUID, entry: TimesheetCreate
    ) -> TimesheetEntry:
        """Create a new timesheet entry for the given user.

        Args:
            user_id: The authenticated user's ID.
            entry: Validated timesheet creation data.

        Returns:
            The newly created TimesheetEntry.
        """
        new_entry = TimesheetEntry(
            user_id=user_id,
            entry_date=entry.entry_date,
            jira_ref=entry.jira_ref,
            description=entry.description,
            hours=float(entry.hours),
            source=entry.source,
            status="draft",
        )
        self.db.add(new_entry)
        await self.db.flush()
        await self.db.refresh(new_entry)
        logger.info(
            "Created timesheet entry %s for user %s", new_entry.id, user_id
        )
        return new_entry

    async def get_entries(
        self, user_id: UUID, filters: TimesheetFilter
    ) -> PaginatedResult[TimesheetResponse]:
        """Retrieve paginated timesheet entries for a user with optional filtering.

        Entries are sorted by created_at descending. Max 50 per page.
        Supports date range filtering (inclusive) and case-insensitive search.

        Args:
            user_id: The authenticated user's ID.
            filters: Query parameters for pagination, date range, and search.

        Returns:
            PaginatedResult containing matching entries and pagination metadata.
        """
        # Base query: only the user's own entries
        base_conditions = [TimesheetEntry.user_id == user_id]

        # Date range filtering (inclusive of start and end)
        if filters.start_date:
            base_conditions.append(TimesheetEntry.entry_date >= filters.start_date)
        if filters.end_date:
            base_conditions.append(TimesheetEntry.entry_date <= filters.end_date)

        # Case-insensitive search in description and jira_ref
        if filters.search:
            search_term = f"%{filters.search}%"
            base_conditions.append(
                or_(
                    TimesheetEntry.description.ilike(search_term),
                    TimesheetEntry.jira_ref.ilike(search_term),
                )
            )

        # Count total matching entries
        count_query = select(func.count()).select_from(TimesheetEntry).where(
            and_(*base_conditions)
        )
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Calculate pagination
        page_size = filters.page_size
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (filters.page - 1) * page_size

        # Fetch entries sorted by created_at descending
        query = (
            select(TimesheetEntry)
            .where(and_(*base_conditions))
            .order_by(TimesheetEntry.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await self.db.execute(query)
        entries = result.scalars().all()

        # Convert to response schemas
        items = [self._to_response(entry) for entry in entries]

        return PaginatedResult[TimesheetResponse](
            items=items,
            total=total,
            page=filters.page,
            pages=total_pages,
        )

    async def update_entry(
        self, user_id: UUID, entry_id: UUID, update: TimesheetUpdate
    ) -> TimesheetEntry:
        """Update an existing timesheet entry.

        Enforces ownership (403) and immutability of approved entries (409).

        Args:
            user_id: The authenticated user's ID.
            entry_id: The ID of the entry to update.
            update: Validated partial update data.

        Returns:
            The updated TimesheetEntry.

        Raises:
            EntryNotFoundError: If entry does not exist.
            OwnershipError: If entry belongs to another user.
            ApprovedEntryError: If entry status is 'approved'.
        """
        entry = await self._get_entry(entry_id)

        if entry is None:
            raise EntryNotFoundError(f"Timesheet entry {entry_id} not found.")

        if entry.user_id != user_id:
            raise OwnershipError(
                "You do not have permission to modify this entry."
            )

        if entry.status == "approved":
            raise ApprovedEntryError(
                "Approved entries cannot be modified."
            )

        # Apply partial updates
        update_data = update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None:
                setattr(entry, field, value)

        await self.db.flush()
        await self.db.refresh(entry)
        logger.info("Updated timesheet entry %s for user %s", entry_id, user_id)
        return entry

    async def delete_entry(self, user_id: UUID, entry_id: UUID) -> None:
        """Delete a timesheet entry.

        Enforces ownership (403) and immutability of approved entries (409).
        Nullifies any audit_log references to avoid FK constraint violations.

        Args:
            user_id: The authenticated user's ID.
            entry_id: The ID of the entry to delete.

        Raises:
            EntryNotFoundError: If entry does not exist.
            OwnershipError: If entry belongs to another user.
            ApprovedEntryError: If entry status is 'approved'.
        """
        entry = await self._get_entry(entry_id)

        if entry is None:
            raise EntryNotFoundError(f"Timesheet entry {entry_id} not found.")

        if entry.user_id != user_id:
            raise OwnershipError(
                "You do not have permission to delete this entry."
            )

        if entry.status == "approved":
            raise ApprovedEntryError(
                "Approved entries cannot be deleted."
            )

        # Nullify audit_log references to this entry (avoid FK violation)
        from sqlalchemy import text, update
        from app.models.audit_log import AuditLog
        await self.db.execute(
            update(AuditLog)
            .where(AuditLog.entry_id == entry_id)
            .values(entry_id=None)
        )

        await self.db.delete(entry)
        await self.db.flush()
        logger.info("Deleted timesheet entry %s for user %s", entry_id, user_id)

    async def validate_entry(
        self, entry: TimesheetCreate | TimesheetUpdate
    ) -> list[dict]:
        """Validate a timesheet entry against business rules.

        This method is primarily for programmatic validation checks beyond
        what Pydantic handles. Pydantic validators on the schemas handle
        most validation at the request parsing stage.

        Args:
            entry: The entry data to validate.

        Returns:
            A list of validation error dicts (empty if valid).
        """
        errors: list[dict] = []
        # Pydantic handles structural validation. This method can be extended
        # for cross-field or database-level validation if needed.
        return errors

    async def _get_entry(self, entry_id: UUID) -> Optional[TimesheetEntry]:
        """Fetch a single timesheet entry by ID.

        Args:
            entry_id: The entry's unique identifier.

        Returns:
            The TimesheetEntry if found, otherwise None.
        """
        query = select(TimesheetEntry).where(TimesheetEntry.id == entry_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    def _to_response(entry: TimesheetEntry) -> TimesheetResponse:
        """Convert a TimesheetEntry model to a TimesheetResponse schema.

        Args:
            entry: The SQLAlchemy model instance.

        Returns:
            A Pydantic response schema instance.
        """
        return TimesheetResponse(
            id=entry.id,
            user_id=entry.user_id,
            entry_date=entry.entry_date,
            jira_ref=entry.jira_ref,
            description=entry.description,
            hours=float(entry.hours),
            status=entry.status,
            source=entry.source,
            created_at=entry.created_at.isoformat() if entry.created_at else "",
            updated_at=entry.updated_at.isoformat() if entry.updated_at else None,
        )
