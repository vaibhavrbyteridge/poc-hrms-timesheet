"""Performance analytics endpoints.

Endpoints:
- GET /api/performance/dashboard       → Full performance dashboard
- GET /api/performance/score           → Performance score with breakdown
- GET /api/performance/utilization     → Work utilization metrics
- GET /api/performance/progress        → Combined KPI/Jira progress
- GET /api/performance/feedback        → AI-generated feedback
- GET /api/performance/next-actions    → Prioritized action items

All endpoints require authentication (valid JWT).
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings, Settings
from app.database.engine import get_db_session
from app.services.performance_service import PerformanceService
from app.services.jira_service import JiraService, JiraApiError
from app.schemas.performance import (
    PerformanceDashboardResponse,
    PerformanceScoreResponse,
    WorkUtilizationResponse,
    CombinedProgressResponse,
    AIFeedbackResponse,
    NextActionsResponse,
    ScoreBreakdownResponse,
    JiraProgressResponse,
    KPIProgressResponse,
    WeeklyTrendItem,
    NextActionResponse,
    TimeUtilizationBySourceResponse,
    TimeUtilizationBySourceItem,
    GenerateAIFeedbackRequest,
    GenerateAIFeedbackResponse,
)

logger = logging.getLogger("app.routers.performance")

router = APIRouter(prefix="/api/performance", tags=["performance"])


def _get_user_id(request: Request) -> UUID:
    """Extract authenticated user_id from request state."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UUID(user_id) if isinstance(user_id, str) else user_id


async def get_jira_tickets_from_db(user_id: UUID, db: AsyncSession) -> list[dict]:
    """Fetch Jira tickets from todo_tasks table (synced data)."""
    from sqlalchemy import and_, select
    from app.models.todo_task import ToDoTask
    
    stmt = select(ToDoTask).where(
        and_(
            ToDoTask.user_id == user_id,
            ToDoTask.source == "jira",
            ToDoTask.status.in_(["active", "completed"]),
        )
    ).order_by(ToDoTask.fetched_at.desc())
    
    result = await db.execute(stmt)
    synced_tasks = result.scalars().all()
    
    return [
        {
            "ticket_id": task.jira_ref or task.external_id,
            "summary": task.description or task.title,
            "story_points": task.story_points,
            "status": "Done" if task.status == "completed" else "In Progress",
            "sprint_name": task.project_name,
        }
        for task in synced_tasks
    ]


async def get_jira_tickets(user_id: UUID, db: AsyncSession, settings: Settings):
    """Fetch Jira tickets - prefer synced data, fall back to API."""
    # First try synced data from todo_tasks
    synced_tickets = await get_jira_tickets_from_db(user_id, db)
    if synced_tickets:
        return synced_tickets
    
    # Fall back to direct API call
    try:
        jira_service = JiraService(settings=settings)
        tickets = await jira_service.get_user_tickets(user_id, days=30)
        return [t.to_dict() for t in tickets]
    except JiraApiError:
        logger.warning("Could not fetch Jira tickets for user %s", user_id)
        return []


def _dataclass_to_response(obj, response_class):
    """Convert dataclass to Pydantic response model."""
    if hasattr(obj, '__dataclass_fields__'):
        data = {k: getattr(obj, k) for k in obj.__dataclass_fields__}
        # Handle nested objects
        for key, val in data.items():
            if hasattr(val, '__dataclass_fields__'):
                data[key] = _dataclass_to_response(val, None)
            elif isinstance(val, list):
                data[key] = [
                    _dataclass_to_response(item, None) if hasattr(item, '__dataclass_fields__') else item
                    for item in val
                ]
        return data if response_class is None else response_class(**data)
    return obj


@router.get("/dashboard", response_model=PerformanceDashboardResponse)
async def get_performance_dashboard(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    period: Annotated[str, Query(description="Time period: weekly or monthly")] = "monthly",
) -> PerformanceDashboardResponse:
    """Get complete performance dashboard with all metrics.
    
    Returns overall score, breakdown, work utilization, progress metrics,
    AI feedback, and prioritized next actions.
    """
    user_id = _get_user_id(request)
    
    # Fetch Jira tickets from synced data
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    # Create service and get dashboard
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, period)
    
    # Convert dataclasses to response
    return PerformanceDashboardResponse(
        overall_score=dashboard.overall_score,
        score_breakdown=ScoreBreakdownResponse(**_dataclass_to_response(dashboard.score_breakdown, None)),
        work_utilization=WorkUtilizationResponse(
            **{k: v for k, v in _dataclass_to_response(dashboard.work_utilization, None).items()
               if k != 'weekly_trend' and k != 'monthly_trend'},
            weekly_trend=[WeeklyTrendItem(**w) for w in dashboard.work_utilization.weekly_trend],
            monthly_trend=[WeeklyTrendItem(**m) for m in dashboard.work_utilization.monthly_trend],
        ),
        combined_progress=CombinedProgressResponse(
            jira=JiraProgressResponse(**_dataclass_to_response(dashboard.combined_progress.jira, None)),
            kpi=KPIProgressResponse(**_dataclass_to_response(dashboard.combined_progress.kpi, None)),
            overall_status=dashboard.combined_progress.overall_status,
            ai_recommendations=dashboard.combined_progress.ai_recommendations,
        ),
        ai_feedback=AIFeedbackResponse(**_dataclass_to_response(dashboard.ai_feedback, None)),
        next_actions=[NextActionResponse(**_dataclass_to_response(a, None)) for a in dashboard.next_actions],
        period=dashboard.period,
        generated_at=dashboard.generated_at,
    )


@router.get("/score", response_model=PerformanceScoreResponse)
async def get_performance_score(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    period: Annotated[str, Query(description="Time period: weekly or monthly")] = "monthly",
) -> PerformanceScoreResponse:
    """Get performance score with component breakdown."""
    user_id = _get_user_id(request)
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, period)
    
    return PerformanceScoreResponse(
        overall_score=dashboard.overall_score,
        score_breakdown=ScoreBreakdownResponse(**_dataclass_to_response(dashboard.score_breakdown, None)),
        period=dashboard.period,
        generated_at=dashboard.generated_at,
    )


@router.get("/utilization", response_model=WorkUtilizationResponse)
async def get_work_utilization(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    period: Annotated[str, Query(description="Time period: weekly or monthly")] = "monthly",
) -> WorkUtilizationResponse:
    """Get work and utilization metrics."""
    user_id = _get_user_id(request)
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, period)
    
    util = dashboard.work_utilization
    return WorkUtilizationResponse(
        total_hours_logged=util.total_hours_logged,
        expected_hours=util.expected_hours,
        average_hours_per_day=util.average_hours_per_day,
        days_worked=util.days_worked,
        underutilized_days=util.underutilized_days,
        overworked_days=util.overworked_days,
        workload_status=util.workload_status,
        weekly_trend=[WeeklyTrendItem(**w) for w in util.weekly_trend],
        monthly_trend=[WeeklyTrendItem(**m) for m in util.monthly_trend],
    )


@router.get("/progress", response_model=CombinedProgressResponse)
async def get_combined_progress(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CombinedProgressResponse:
    """Get combined KPI, KRA, and Jira progress."""
    user_id = _get_user_id(request)
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, "monthly")
    
    progress = dashboard.combined_progress
    return CombinedProgressResponse(
        jira=JiraProgressResponse(**_dataclass_to_response(progress.jira, None)),
        kpi=KPIProgressResponse(**_dataclass_to_response(progress.kpi, None)),
        overall_status=progress.overall_status,
        ai_recommendations=progress.ai_recommendations,
    )


@router.get("/feedback", response_model=AIFeedbackResponse)
async def get_ai_feedback(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AIFeedbackResponse:
    """Get AI-generated performance feedback."""
    user_id = _get_user_id(request)
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, "monthly")
    
    return AIFeedbackResponse(**_dataclass_to_response(dashboard.ai_feedback, None))


@router.get("/next-actions", response_model=NextActionsResponse)
async def get_next_actions(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> NextActionsResponse:
    """Get prioritized list of recommended next actions.
    
    This is the main AI-powered feature that tells the employee
    what they should focus on based on their current state.
    """
    user_id = _get_user_id(request)
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, "monthly")
    
    return NextActionsResponse(
        actions=[NextActionResponse(**_dataclass_to_response(a, None)) for a in dashboard.next_actions],
        generated_at=dashboard.generated_at,
    )


# Source label and color mappings for the pie chart
SOURCE_CONFIG = {
    "jira": {"label": "Jira Tasks", "color": "#3B82F6"},  # Blue
    "calendar": {"label": "Calendar Events", "color": "#10B981"},  # Green
    "teams_call": {"label": "Teams Meetings", "color": "#8B5CF6"},  # Purple
    "user_input": {"label": "Manual Entries", "color": "#F59E0B"},  # Amber
    "kpi_kra": {"label": "KPI/KRA Work", "color": "#EF4444"},  # Red
}


@router.get("/time-utilization-by-source", response_model=TimeUtilizationBySourceResponse)
async def get_time_utilization_by_source(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    period: Annotated[str, Query(description="Time period: weekly, monthly, or all_time")] = "monthly",
) -> TimeUtilizationBySourceResponse:
    """Get time utilization breakdown by source for pie chart visualization.
    
    Returns hours logged grouped by source (jira, calendar, teams_call, user_input, kpi_kra)
    with percentages and colors for the pie chart.
    """
    from datetime import date, timedelta
    from sqlalchemy import func, select
    from app.models.timesheet import TimesheetEntry
    
    user_id = _get_user_id(request)
    today = date.today()
    
    # Calculate date range based on period
    if period == "weekly":
        # Current week (Monday to Sunday)
        days_since_monday = today.weekday()
        start_date = today - timedelta(days=days_since_monday)
        end_date = today
    elif period == "monthly":
        # Current month
        start_date = today.replace(day=1)
        end_date = today
    else:  # all_time
        # All entries (use a very old start date)
        start_date = date(2020, 1, 1)
        end_date = today
    
    # Query timesheet entries grouped by source
    stmt = (
        select(
            TimesheetEntry.source,
            func.sum(TimesheetEntry.hours).label("total_hours"),
            func.count(TimesheetEntry.id).label("entry_count"),
        )
        .where(
            TimesheetEntry.user_id == user_id,
            TimesheetEntry.entry_date >= start_date,
            TimesheetEntry.entry_date <= end_date,
        )
        .group_by(TimesheetEntry.source)
        .order_by(func.sum(TimesheetEntry.hours).desc())
    )
    
    result = await db.execute(stmt)
    rows = result.all()
    
    # Calculate total hours
    total_hours = sum(float(row.total_hours or 0) for row in rows)
    
    # Build breakdown with percentages and colors
    breakdown = []
    for row in rows:
        source = row.source
        hours = float(row.total_hours or 0)
        entry_count = row.entry_count or 0
        
        # Get source config (fallback if source not in mapping)
        config = SOURCE_CONFIG.get(source, {"label": source.replace("_", " ").title(), "color": "#6B7280"})
        
        percentage = round((hours / total_hours * 100), 1) if total_hours > 0 else 0.0
        
        breakdown.append(TimeUtilizationBySourceItem(
            source=source,
            source_label=config["label"],
            hours=round(hours, 2),
            percentage=percentage,
            color=config["color"],
            entry_count=entry_count,
        ))
    
    return TimeUtilizationBySourceResponse(
        total_hours=round(total_hours, 2),
        breakdown=breakdown,
        period=period,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
    )


# LLM prompt for generating AI performance feedback.
# NOTE: The backend calculates ALL deterministic metrics (score, hours, rates).
# The LLM only INTERPRETS the supplied data — it must never invent numbers,
# task details, deadlines, priorities or claim data that isn't present below.
AI_FEEDBACK_PROMPT = """You are an AI Performance Coach analysing an employee's REAL work data to provide grounded, specific feedback.

You are given deterministic metrics AND item-level detail. Use the item-level detail to make your feedback SPECIFIC — reference actual Jira ticket IDs, KPI names and real numbers wherever possible.

## SCORE BREAKDOWN (calculated by the system — do NOT recalculate):
- Timesheet Compliance: {timesheet_score}/25
- Jira Completion: {jira_score}/25
- KPI Progress: {kpi_score}/25
- Work Consistency: {consistency_score}/15
- Overall Score: {total_score}/100

## WORK / TIMESHEET ({period} period):
{timesheet_summary}

## TIME BY SOURCE:
{time_by_source}

## TODAY ({today}):
{today_summary}

## JIRA (aggregate):
{jira_summary}

## PENDING JIRA TICKETS (item-level):
{jira_pending_items}

## COMPLETED JIRA TICKETS (item-level):
{jira_completed_items}

## KPI (aggregate):
{kpi_summary}

## KPI ITEMS (item-level):
{kpi_items}

You MUST respond in valid JSON with this EXACT structure:
{{
  "ai_priority": "ONE sentence naming the single biggest opportunity right now, grounded in a real number or item (e.g. 'Your biggest opportunity is Jira completion: 3 tickets remain and only 50% of story points are done').",
  "summary": "Two or three sentences summarising overall performance status.",
  "strengths": ["2-4 specific things done well, with real numbers or item names"],
  "areas_for_attention": ["2-4 specific gaps, each with a concrete number or named item"],
  "upcoming_risks": ["1-3 real risks/deadlines — only if the data supports them"],
  "recommended_actions": ["3-5 specific, actionable recommendations ordered by impact"],
  "next_actions": [
    {{
      "priority": 1,
      "category": "timesheet|jira|kpi|workload",
      "title": "Short action title — name the actual ticket/KPI when known (e.g. 'Complete SCRUM-111')",
      "description": "WHY this matters, grounded in real data (e.g. 'You have 3 pending Jira tasks and this one is still To Do').",
      "urgency": "critical|high|medium|low",
      "due_info": "Real deadline/date if present in the data, otherwise omit"
    }}
  ]
}}

STRICT RULES:
1. Use ONLY the data supplied above. NEVER invent ticket details, deadlines, priorities, hours or completion percentages.
2. Prefer naming the actual Jira ticket ID or KPI title in next_actions when the item-level lists contain them.
3. Every recommendation must explain WHY using a real metric or item.
4. Do NOT claim a task is overdue unless a real due date proves it. Jira due dates are NOT provided, so never assert Jira due dates.
5. Do NOT treat missing data as a failure. If there are no KPIs, say KPIs aren't configured — do not penalise.
6. Set urgency "critical" only for KPI deadlines within 2 days or metrics severely behind target.
7. Include 3-5 next_actions max, ordered by priority (1 = most important).
8. Never expose internal tool/function names to the user.
9. Respond ONLY with valid JSON — no markdown fences, no prose outside the JSON."""


_DONE_STATUSES = {"done", "closed", "resolved", "complete"}


async def _build_ai_context(
    user_id: UUID,
    db: AsyncSession,
    dashboard,
    jira_tickets: list[dict],
) -> dict:
    """Gather REAL item-level context for the AI feedback prompt.

    Reuses existing data (already-fetched Jira tickets, dashboard metrics) and
    a few cheap queries (today's timesheet + completed work + time-by-source).
    No new tables, no invented values.
    """
    from datetime import date
    from sqlalchemy import func, select
    from app.models.timesheet import TimesheetEntry
    from app.models.completed_task import CompletedTask

    today = date.today()

    # --- Jira item-level split (from already-synced tickets) ---
    pending, completed = [], []
    for t in jira_tickets:
        status = (t.get("status") or "").lower()
        sp = t.get("story_points")
        sp_txt = f", {sp} SP" if sp else ""
        sprint = t.get("sprint_name")
        sprint_txt = f", sprint: {sprint}" if sprint else ""
        line = f"- {t.get('ticket_id')}: {t.get('summary')} (status: {t.get('status')}{sp_txt}{sprint_txt})"
        (completed if status in _DONE_STATUSES else pending).append(line)

    jira_pending_items = "\n".join(pending[:15]) or "None — no pending Jira tickets."
    jira_completed_items = "\n".join(completed[:15]) or "None recorded."

    # --- KPI item-level (reuse the service's KPI progress + definitions) ---
    kpi_items_lines: list[str] = []
    try:
        from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion
        q = await db.execute(
            select(KPIQuarter)
            .where(
                KPIQuarter.is_active == True,  # noqa: E712
                KPIQuarter.start_date <= today,
                KPIQuarter.end_date >= today,
            )
            .order_by(KPIQuarter.start_date.desc())
            .limit(1)
        )
        quarter = q.scalar_one_or_none()
        if quarter:
            kdefs = (
                await db.execute(select(KPIDefinition).where(KPIDefinition.quarter_id == quarter.id))
            ).scalars().all()
            done_ids = {
                c.kpi_id
                for c in (
                    await db.execute(
                        select(KPICompletion).where(
                            KPICompletion.user_id == user_id,
                            KPICompletion.is_completed == True,  # noqa: E712
                        )
                    )
                ).scalars().all()
            }
            for k in kdefs:
                tag = "mandatory" if k.is_mandatory else "optional"
                state = "completed" if k.id in done_ids else "pending"
                kpi_items_lines.append(f"- {k.title} ({tag}, {state})")
    except Exception:  # pragma: no cover - KPI context is best-effort
        logger.warning("Could not build KPI item context for user %s", user_id)
    kpi_items = "\n".join(kpi_items_lines[:20]) or "None — no KPIs configured for the active quarter."

    # --- Today's real numbers ---
    today_rows = (
        await db.execute(
            select(TimesheetEntry.source, func.sum(TimesheetEntry.hours))
            .where(TimesheetEntry.user_id == user_id, TimesheetEntry.entry_date == today)
            .group_by(TimesheetEntry.source)
        )
    ).all()
    hours_today = sum(float(r[1] or 0) for r in today_rows)
    meeting_hours_today = sum(
        float(r[1] or 0) for r in today_rows if r[0] in ("teams_call", "calendar")
    )
    meeting_count_today = (
        await db.execute(
            select(func.count(TimesheetEntry.id)).where(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date == today,
                TimesheetEntry.source.in_(("teams_call", "calendar")),
            )
        )
    ).scalar() or 0
    remaining_capacity = max(0.0, 8.0 - hours_today)

    completed_today = (
        await db.execute(
            select(CompletedTask.title, CompletedTask.hours_worked)
            .where(CompletedTask.user_id == user_id, CompletedTask.work_date == today)
        )
    ).all()
    completed_today_txt = (
        "\n".join(f"- {row[0]} ({float(row[1] or 0):.1f}h)" for row in completed_today[:10])
        or "None logged yet today."
    )

    today_summary = (
        f"- Logged today: {hours_today:.1f}h of 8h (remaining capacity: {remaining_capacity:.1f}h)\n"
        f"- Meetings today: {meeting_count_today} ({meeting_hours_today:.1f}h)\n"
        f"- Completed work today:\n{completed_today_txt}"
    )

    # --- Time by source (period-scoped, reuse dashboard util) ---
    tbs_rows = (
        await db.execute(
            select(TimesheetEntry.source, func.sum(TimesheetEntry.hours))
            .where(TimesheetEntry.user_id == user_id)
            .group_by(TimesheetEntry.source)
            .order_by(func.sum(TimesheetEntry.hours).desc())
        )
    ).all()
    tbs_total = sum(float(r[1] or 0) for r in tbs_rows) or 1.0
    time_by_source = (
        "\n".join(
            f"- {SOURCE_CONFIG.get(r[0], {}).get('label', r[0])}: {float(r[1] or 0):.1f}h "
            f"({float(r[1] or 0) / tbs_total * 100:.0f}%)"
            for r in tbs_rows
        )
        or "No time logged yet."
    )

    return {
        "jira_pending_items": jira_pending_items,
        "jira_completed_items": jira_completed_items,
        "kpi_items": kpi_items,
        "today_summary": today_summary,
        "today": today.isoformat(),
        "time_by_source": time_by_source,
    }


@router.post("/generate-ai-feedback", response_model=GenerateAIFeedbackResponse)
async def generate_ai_feedback(
    request: Request,
    body: GenerateAIFeedbackRequest,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenerateAIFeedbackResponse:
    """Generate AI feedback using LLM based on user's performance data.
    
    This endpoint calls the LLM to generate personalized feedback including:
    - Summary of performance
    - Strengths
    - Areas for attention
    - Upcoming risks
    - Recommended actions
    - Prioritized next actions
    """
    import json
    import re
    from datetime import datetime
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_groq import ChatGroq
    
    user_id = _get_user_id(request)
    period = body.period
    
    # Get performance data for context
    jira_tickets = await get_jira_tickets(user_id, db, settings)
    service = PerformanceService(db=db, jira_tickets=jira_tickets)
    dashboard = await service.get_performance_dashboard(user_id, period)
    
    # Build summaries for the prompt
    util = dashboard.work_utilization
    timesheet_summary = f"""- Total hours logged: {util.total_hours_logged}h (expected: {util.expected_hours}h)
- Average hours per day: {util.average_hours_per_day}h
- Days worked: {util.days_worked}
- Underutilized days: {util.underutilized_days}
- Overworked days: {util.overworked_days}
- Workload status: {util.workload_status}"""
    
    jira = dashboard.combined_progress.jira
    jira_summary = f"""- Tasks assigned: {jira.tasks_assigned}
- Tasks completed: {jira.tasks_completed}
- Completion rate: {jira.completion_rate}%
- Story points total: {jira.story_points_total}
- Story points completed: {jira.story_points_completed}
- Status: {jira.status}"""
    
    kpi = dashboard.combined_progress.kpi
    kpi_summary = f"""- Total KPIs: {kpi.total_kpis}
- Completed KPIs: {kpi.completed_kpis}
- Mandatory KPIs: {kpi.mandatory_total} (completed: {kpi.mandatory_completed})
- Progress: {kpi.progress_percentage}%
- Days remaining: {kpi.days_remaining}
- Deadline: {kpi.deadline}
- Status: {kpi.status}"""
    
    score = dashboard.score_breakdown

    # Gather REAL item-level context (pending/completed Jira, KPI items,
    # today's hours/meetings/completed work, time by source).
    ctx = await _build_ai_context(user_id, db, dashboard, jira_tickets)

    # Build the prompt
    prompt_content = AI_FEEDBACK_PROMPT.format(
        period=period,
        timesheet_summary=timesheet_summary,
        jira_summary=jira_summary,
        kpi_summary=kpi_summary,
        timesheet_score=score.timesheet_compliance,
        jira_score=score.jira_completion,
        kpi_score=score.kpi_progress,
        consistency_score=score.work_consistency,
        total_score=score.total,
        jira_pending_items=ctx["jira_pending_items"],
        jira_completed_items=ctx["jira_completed_items"],
        kpi_items=ctx["kpi_items"],
        today_summary=ctx["today_summary"],
        today=ctx["today"],
        time_by_source=ctx["time_by_source"],
    )
    
    # Call LLM
    llm = ChatGroq(
        api_key=settings.groq_api_key,
        model_name=settings.groq_model,
        temperature=0.3,
        max_tokens=2048,
    )
    
    messages = [
        SystemMessage(content=prompt_content),
        HumanMessage(content="Generate comprehensive performance feedback based on the data provided."),
    ]
    
    try:
        response = llm.invoke(messages)
        response_text = response.content.strip()
        
        # Parse JSON response
        # Handle markdown code blocks if present
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.strip().startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.strip() == "```" and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            response_text = "\n".join(json_lines)
        
        # Clean and parse
        clean_text = re.sub(r'[\x00-\x1f\x7f]', ' ', response_text)
        parsed = json.loads(clean_text)
        
        # Build response
        ai_feedback = AIFeedbackResponse(
            summary=parsed.get("summary", "Performance data analyzed."),
            ai_priority=parsed.get("ai_priority"),
            strengths=parsed.get("strengths", []),
            areas_for_attention=parsed.get("areas_for_attention", []),
            upcoming_risks=parsed.get("upcoming_risks", []),
            recommended_actions=parsed.get("recommended_actions", []),
        )
        
        next_actions = []
        for action in parsed.get("next_actions", [])[:5]:
            next_actions.append(NextActionResponse(
                priority=action.get("priority", 1),
                category=action.get("category", "workload"),
                title=action.get("title", "Review task"),
                description=action.get("description", ""),
                urgency=action.get("urgency", "medium"),
                due_info=action.get("due_info"),
            ))
        
        return GenerateAIFeedbackResponse(
            ai_feedback=ai_feedback,
            next_actions=next_actions,
            generated_at=datetime.utcnow().isoformat(),
            is_ai_generated=True,
        )
        
    except Exception as e:
        logger.error("Failed to generate AI feedback: %s", e, exc_info=True)
        # Return fallback response using rule-based data
        return GenerateAIFeedbackResponse(
            ai_feedback=AIFeedbackResponse(
                summary="Unable to generate AI feedback at this time. Please try again.",
                strengths=[],
                areas_for_attention=[],
                upcoming_risks=[],
                recommended_actions=["Try generating feedback again in a few moments."],
            ),
            next_actions=[],
            generated_at=datetime.utcnow().isoformat(),
            is_ai_generated=False,
        )
