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


# LLM prompt for generating AI performance feedback
AI_FEEDBACK_PROMPT = """You are an AI Performance Coach analyzing an employee's work data to provide actionable feedback.

Based on the following data, generate comprehensive performance feedback:

## TIMESHEET DATA (Hours Logged):
{timesheet_summary}

## JIRA PROGRESS:
{jira_summary}

## KPI PROGRESS:
{kpi_summary}

## SCORE BREAKDOWN:
- Timesheet Compliance: {timesheet_score}/25
- Jira Completion: {jira_score}/25
- KPI Progress: {kpi_score}/25
- Work Consistency: {consistency_score}/15
- Overall Score: {total_score}/100

You MUST respond in valid JSON format with this exact structure:
{{
  "summary": "One or two sentences summarizing overall performance status.",
  "strengths": ["List 2-4 specific things the employee is doing well based on the data"],
  "areas_for_attention": ["List 2-4 specific areas that need improvement with concrete numbers"],
  "upcoming_risks": ["List 1-3 potential risks or deadlines to be aware of"],
  "recommended_actions": ["List 3-5 specific, actionable recommendations prioritized by impact"],
  "next_actions": [
    {{
      "priority": 1,
      "category": "timesheet|jira|kpi|workload",
      "title": "Short action title",
      "description": "Brief description with specific numbers",
      "urgency": "critical|high|medium|low",
      "due_info": "When this should be done"
    }}
  ]
}}

RULES:
1. Be specific with numbers and data (e.g., "You have 5 pending Jira tasks" not "You have some pending tasks").
2. Prioritize recommendations based on urgency and impact.
3. For next_actions, include 3-5 items max, ordered by priority.
4. Set urgency to "critical" only for items due within 2 days or severely behind targets.
5. Be encouraging but honest about areas needing improvement.
6. Focus on actionable advice, not generic statements.
7. Respond ONLY with valid JSON. No markdown, no explanations outside JSON."""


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
    
    # Build the prompt
    prompt_content = AI_FEEDBACK_PROMPT.format(
        timesheet_summary=timesheet_summary,
        jira_summary=jira_summary,
        kpi_summary=kpi_summary,
        timesheet_score=score.timesheet_compliance,
        jira_score=score.jira_completion,
        kpi_score=score.kpi_progress,
        consistency_score=score.work_consistency,
        total_score=score.total,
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
