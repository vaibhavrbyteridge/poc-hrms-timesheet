"""Tool to retrieve KPI/KRA data for the AI timesheet assistant.

This tool provides KPI progress information for the chatbot to:
- Remind users about pending KPIs
- Include KPI status in daily summaries
- Answer questions about KPI progress
"""

import logging
from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from sqlalchemy.orm import selectinload

from app.database.engine import get_engine
from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion

logger = logging.getLogger(__name__)


async def retrieve_kpi_data(user_id: str) -> dict:
    """Retrieve KPI/KRA progress data for a user.

    This tool fetches the user's current quarter KPI progress including:
    - Total KPIs and completed count
    - Mandatory KPIs and completion status
    - Days remaining in the quarter
    - List of incomplete KPIs (both mandatory and optional)

    Args:
        user_id: The user's ID (as string UUID).

    Returns:
        A dictionary containing:
        - has_active_quarter: bool - Whether there's an active KPI quarter
        - quarter_name: str - Name of the quarter (e.g., "Q3 2026")
        - total_kpis: int - Total number of KPIs
        - completed_kpis: int - Number of completed KPIs
        - mandatory_total: int - Total mandatory KPIs
        - mandatory_completed: int - Completed mandatory KPIs
        - days_remaining: int - Days left in the quarter
        - deadline: str - Quarter end date
        - incomplete_mandatory: list - List of incomplete mandatory KPI titles
        - incomplete_optional: list - List of incomplete optional KPI titles
        - progress_percentage: float - Overall progress percentage
        - status: str - Overall status (On Track, At Risk, Behind)
        - error: str | None - Error message if fetch failed
    """
    engine = get_engine()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    result = {
        "has_active_quarter": False,
        "quarter_name": None,
        "total_kpis": 0,
        "completed_kpis": 0,
        "mandatory_total": 0,
        "mandatory_completed": 0,
        "days_remaining": 0,
        "deadline": None,
        "incomplete_mandatory": [],
        "incomplete_optional": [],
        "progress_percentage": 0.0,
        "status": "No KPIs",
        "error": None,
    }

    try:
        user_uuid = UUID(user_id)
        today = date.today()

        async with session_factory() as session:
            # Find the current active quarter
            quarter_query = (
                select(KPIQuarter)
                .options(selectinload(KPIQuarter.kpis))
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
            quarter_result = await session.execute(quarter_query)
            quarter = quarter_result.scalar_one_or_none()

            if not quarter:
                logger.info("No active KPI quarter found for user %s", user_id)
                return result

            result["has_active_quarter"] = True
            result["quarter_name"] = quarter.name
            result["deadline"] = quarter.end_date.isoformat()
            result["days_remaining"] = (quarter.end_date - today).days

            # Get user's completions for this quarter's KPIs
            kpi_ids = [kpi.id for kpi in quarter.kpis]
            if not kpi_ids:
                result["status"] = "No KPIs Defined"
                return result

            completions_query = select(KPICompletion).where(
                and_(
                    KPICompletion.kpi_id.in_(kpi_ids),
                    KPICompletion.user_id == user_uuid,
                )
            )
            completions_result = await session.execute(completions_query)
            completions = {c.kpi_id: c for c in completions_result.scalars().all()}

            # Calculate progress
            total_kpis = len(quarter.kpis)
            completed_kpis = 0
            mandatory_total = 0
            mandatory_completed = 0
            incomplete_mandatory = []
            incomplete_optional = []

            for kpi in quarter.kpis:
                completion = completions.get(kpi.id)
                is_completed = completion.is_completed if completion else False

                if kpi.is_mandatory:
                    mandatory_total += 1
                    if is_completed:
                        mandatory_completed += 1
                    else:
                        incomplete_mandatory.append(kpi.title)
                else:
                    if is_completed:
                        completed_kpis += 1
                    else:
                        incomplete_optional.append(kpi.title)

                if is_completed:
                    completed_kpis += 1

            # Update result
            result["total_kpis"] = total_kpis
            result["completed_kpis"] = completed_kpis
            result["mandatory_total"] = mandatory_total
            result["mandatory_completed"] = mandatory_completed
            result["incomplete_mandatory"] = incomplete_mandatory
            result["incomplete_optional"] = incomplete_optional

            # Calculate progress percentage
            if total_kpis > 0:
                result["progress_percentage"] = round(
                    (completed_kpis / total_kpis) * 100, 1
                )

            # Determine status
            days_remaining = result["days_remaining"]
            mandatory_remaining = mandatory_total - mandatory_completed

            if mandatory_remaining == 0 and completed_kpis == total_kpis:
                result["status"] = "Complete"
            elif mandatory_remaining == 0:
                result["status"] = "On Track"
            elif days_remaining < 14 and mandatory_remaining > 0:
                result["status"] = "At Risk"
            elif days_remaining < 7 and mandatory_remaining > 0:
                result["status"] = "Behind"
            else:
                result["status"] = "On Track"

            logger.info(
                "Retrieved KPI data for user %s: %d/%d completed, status=%s",
                user_id,
                completed_kpis,
                total_kpis,
                result["status"],
            )

    except ValueError as e:
        result["error"] = f"Invalid user ID format: {e}"
        logger.error("Invalid user ID for KPI retrieval: %s", user_id)
    except Exception as e:
        result["error"] = f"Failed to retrieve KPI data: {e}"
        logger.error("KPI retrieval failed for user %s: %s", user_id, e, exc_info=True)

    return result
