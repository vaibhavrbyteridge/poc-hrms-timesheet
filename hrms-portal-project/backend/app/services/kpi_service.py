"""KPI service with CRUD operations.

Implements:
- Quarter management (create, read, update, delete)
- KPI definition management
- KPI completion tracking for employees
"""

import logging
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion
from app.schemas.kpi import (
    KPIQuarterCreate,
    KPIQuarterUpdate,
    KPIQuarterResponse,
    KPIQuarterWithKPIsResponse,
    KPIQuarterWithProgressResponse,
    KPIDefinitionCreate,
    KPIDefinitionUpdate,
    KPIDefinitionResponse,
    KPICompletionUpdate,
    KPICompletionResponse,
    KPIWithCompletionResponse,
)

logger = logging.getLogger("app.services.kpi")


class KPINotFoundError(Exception):
    """Raised when a KPI or quarter is not found."""
    pass


class KPIPermissionError(Exception):
    """Raised when user doesn't have permission for an operation."""
    pass


class KPIService:
    """Service handling KPI CRUD operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ========================================================================
    # Quarter Management (Admin only)
    # ========================================================================

    async def create_quarter(
        self, created_by: UUID, data: KPIQuarterCreate
    ) -> KPIQuarterResponse:
        """Create a new KPI quarter."""
        quarter = KPIQuarter(
            name=data.name,
            year=data.year,
            quarter=data.quarter,
            start_date=data.start_date,
            end_date=data.end_date,
            mandatory_count=data.mandatory_count,
            created_by=created_by,
        )
        self.db.add(quarter)
        await self.db.flush()
        await self.db.refresh(quarter)
        logger.info("Created KPI quarter %s by user %s", quarter.id, created_by)
        return self._quarter_to_response(quarter)

    async def get_quarters(self, active_only: bool = True) -> List[KPIQuarterResponse]:
        """Get all KPI quarters."""
        conditions = []
        if active_only:
            conditions.append(KPIQuarter.is_active == True)

        query = (
            select(KPIQuarter)
            .where(and_(*conditions) if conditions else True)
            .order_by(KPIQuarter.year.desc(), KPIQuarter.quarter.desc())
        )
        result = await self.db.execute(query)
        quarters = result.scalars().all()

        responses = []
        for q in quarters:
            resp = self._quarter_to_response(q)
            # Get KPI counts
            count_query = select(func.count()).select_from(KPIDefinition).where(
                KPIDefinition.quarter_id == q.id
            )
            count_result = await self.db.execute(count_query)
            resp.kpi_count = count_result.scalar() or 0

            mandatory_query = select(func.count()).select_from(KPIDefinition).where(
                and_(KPIDefinition.quarter_id == q.id, KPIDefinition.is_mandatory == True)
            )
            mandatory_result = await self.db.execute(mandatory_query)
            resp.mandatory_kpi_count = mandatory_result.scalar() or 0

            responses.append(resp)

        return responses

    async def get_quarter_with_kpis(self, quarter_id: UUID) -> KPIQuarterWithKPIsResponse:
        """Get a quarter with all its KPI definitions."""
        query = (
            select(KPIQuarter)
            .options(selectinload(KPIQuarter.kpis))
            .where(KPIQuarter.id == quarter_id)
        )
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            raise KPINotFoundError(f"Quarter {quarter_id} not found")

        return KPIQuarterWithKPIsResponse(
            id=quarter.id,
            name=quarter.name,
            year=quarter.year,
            quarter=quarter.quarter,
            start_date=quarter.start_date,
            end_date=quarter.end_date,
            mandatory_count=quarter.mandatory_count,
            is_active=quarter.is_active,
            created_by=quarter.created_by,
            created_at=quarter.created_at,
            kpis=[self._kpi_to_response(kpi) for kpi in sorted(quarter.kpis, key=lambda x: x.order_index)],
        )

    async def update_quarter(
        self, quarter_id: UUID, data: KPIQuarterUpdate
    ) -> KPIQuarterResponse:
        """Update a KPI quarter."""
        query = select(KPIQuarter).where(KPIQuarter.id == quarter_id)
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            raise KPINotFoundError(f"Quarter {quarter_id} not found")

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None:
                setattr(quarter, field, value)

        await self.db.flush()
        await self.db.refresh(quarter)
        logger.info("Updated KPI quarter %s", quarter_id)
        return self._quarter_to_response(quarter)

    async def delete_quarter(self, quarter_id: UUID) -> None:
        """Delete a KPI quarter and all its KPIs."""
        query = select(KPIQuarter).where(KPIQuarter.id == quarter_id)
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            raise KPINotFoundError(f"Quarter {quarter_id} not found")

        await self.db.delete(quarter)
        await self.db.flush()
        logger.info("Deleted KPI quarter %s", quarter_id)

    # ========================================================================
    # KPI Definition Management (Admin only)
    # ========================================================================

    async def create_kpi(
        self, quarter_id: UUID, data: KPIDefinitionCreate
    ) -> KPIDefinitionResponse:
        """Create a new KPI definition in a quarter."""
        # Verify quarter exists
        query = select(KPIQuarter).where(KPIQuarter.id == quarter_id)
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            raise KPINotFoundError(f"Quarter {quarter_id} not found")

        kpi = KPIDefinition(
            quarter_id=quarter_id,
            title=data.title,
            description=data.description,
            is_mandatory=data.is_mandatory,
            order_index=data.order_index,
        )
        self.db.add(kpi)
        await self.db.flush()
        await self.db.refresh(kpi)
        logger.info("Created KPI %s in quarter %s", kpi.id, quarter_id)
        return self._kpi_to_response(kpi)

    async def update_kpi(
        self, kpi_id: UUID, data: KPIDefinitionUpdate
    ) -> KPIDefinitionResponse:
        """Update a KPI definition."""
        query = select(KPIDefinition).where(KPIDefinition.id == kpi_id)
        result = await self.db.execute(query)
        kpi = result.scalar_one_or_none()

        if not kpi:
            raise KPINotFoundError(f"KPI {kpi_id} not found")

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None:
                setattr(kpi, field, value)

        await self.db.flush()
        await self.db.refresh(kpi)
        logger.info("Updated KPI %s", kpi_id)
        return self._kpi_to_response(kpi)

    async def delete_kpi(self, kpi_id: UUID) -> None:
        """Delete a KPI definition."""
        query = select(KPIDefinition).where(KPIDefinition.id == kpi_id)
        result = await self.db.execute(query)
        kpi = result.scalar_one_or_none()

        if not kpi:
            raise KPINotFoundError(f"KPI {kpi_id} not found")

        await self.db.delete(kpi)
        await self.db.flush()
        logger.info("Deleted KPI %s", kpi_id)

    # ========================================================================
    # KPI Completion (Employee)
    # ========================================================================

    async def get_user_quarter_progress(
        self, user_id: UUID, quarter_id: UUID
    ) -> KPIQuarterWithProgressResponse:
        """Get a user's progress on a quarter's KPIs."""
        query = (
            select(KPIQuarter)
            .options(selectinload(KPIQuarter.kpis))
            .where(KPIQuarter.id == quarter_id)
        )
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            raise KPINotFoundError(f"Quarter {quarter_id} not found")

        # Get user's completions for this quarter's KPIs
        kpi_ids = [kpi.id for kpi in quarter.kpis]
        completions_query = select(KPICompletion).where(
            and_(
                KPICompletion.kpi_id.in_(kpi_ids),
                KPICompletion.user_id == user_id,
            )
        )
        completions_result = await self.db.execute(completions_query)
        completions = {c.kpi_id: c for c in completions_result.scalars().all()}

        # Build response with completion data
        kpis_with_progress = []
        completed_count = 0
        mandatory_completed = 0

        for kpi in sorted(quarter.kpis, key=lambda x: x.order_index):
            completion = completions.get(kpi.id)
            is_completed = completion.is_completed if completion else False

            if is_completed:
                completed_count += 1
                if kpi.is_mandatory:
                    mandatory_completed += 1

            kpis_with_progress.append(KPIWithCompletionResponse(
                id=kpi.id,
                quarter_id=kpi.quarter_id,
                title=kpi.title,
                description=kpi.description,
                is_mandatory=kpi.is_mandatory,
                order_index=kpi.order_index,
                created_at=kpi.created_at,
                is_completed=is_completed,
                completion_note=completion.completion_note if completion else None,
                completed_at=completion.completed_at if completion else None,
            ))

        return KPIQuarterWithProgressResponse(
            id=quarter.id,
            name=quarter.name,
            year=quarter.year,
            quarter=quarter.quarter,
            start_date=quarter.start_date,
            end_date=quarter.end_date,
            mandatory_count=quarter.mandatory_count,
            is_active=quarter.is_active,
            kpis=kpis_with_progress,
            total_kpis=len(kpis_with_progress),
            completed_kpis=completed_count,
            mandatory_completed=mandatory_completed,
        )

    async def get_current_quarter_progress(
        self, user_id: UUID
    ) -> Optional[KPIQuarterWithProgressResponse]:
        """Get user's progress on the current active quarter."""
        from datetime import date
        today = date.today()

        query = (
            select(KPIQuarter)
            .where(
                and_(
                    KPIQuarter.is_active == True,
                    KPIQuarter.start_date <= today,
                    KPIQuarter.end_date >= today,
                )
            )
            .order_by(KPIQuarter.start_date.desc())
            .limit(1)
        )
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()

        if not quarter:
            return None

        return await self.get_user_quarter_progress(user_id, quarter.id)

    async def update_kpi_completion(
        self, user_id: UUID, kpi_id: UUID, data: KPICompletionUpdate
    ) -> KPICompletionResponse:
        """Update a user's completion status for a KPI."""
        # Verify KPI exists
        kpi_query = select(KPIDefinition).where(KPIDefinition.id == kpi_id)
        kpi_result = await self.db.execute(kpi_query)
        kpi = kpi_result.scalar_one_or_none()

        if not kpi:
            raise KPINotFoundError(f"KPI {kpi_id} not found")

        # Get or create completion record
        completion_query = select(KPICompletion).where(
            and_(
                KPICompletion.kpi_id == kpi_id,
                KPICompletion.user_id == user_id,
            )
        )
        completion_result = await self.db.execute(completion_query)
        completion = completion_result.scalar_one_or_none()

        if not completion:
            completion = KPICompletion(
                kpi_id=kpi_id,
                user_id=user_id,
                is_completed=data.is_completed,
                completion_note=data.completion_note,
                completed_at=datetime.utcnow() if data.is_completed else None,
            )
            self.db.add(completion)
        else:
            completion.is_completed = data.is_completed
            completion.completion_note = data.completion_note
            if data.is_completed and not completion.completed_at:
                completion.completed_at = datetime.utcnow()
            elif not data.is_completed:
                completion.completed_at = None

        await self.db.flush()
        await self.db.refresh(completion)
        logger.info("Updated KPI completion for user %s, kpi %s", user_id, kpi_id)

        return KPICompletionResponse(
            id=completion.id,
            kpi_id=completion.kpi_id,
            user_id=completion.user_id,
            is_completed=completion.is_completed,
            completion_note=completion.completion_note,
            completed_at=completion.completed_at,
        )

    # ========================================================================
    # Helper Methods
    # ========================================================================

    def _quarter_to_response(self, quarter: KPIQuarter) -> KPIQuarterResponse:
        """Convert a KPIQuarter model to response schema."""
        return KPIQuarterResponse(
            id=quarter.id,
            name=quarter.name,
            year=quarter.year,
            quarter=quarter.quarter,
            start_date=quarter.start_date,
            end_date=quarter.end_date,
            mandatory_count=quarter.mandatory_count,
            is_active=quarter.is_active,
            created_by=quarter.created_by,
            created_at=quarter.created_at,
        )

    def _kpi_to_response(self, kpi: KPIDefinition) -> KPIDefinitionResponse:
        """Convert a KPIDefinition model to response schema."""
        return KPIDefinitionResponse(
            id=kpi.id,
            quarter_id=kpi.quarter_id,
            title=kpi.title,
            description=kpi.description,
            is_mandatory=kpi.is_mandatory,
            order_index=kpi.order_index,
            created_at=kpi.created_at,
        )
