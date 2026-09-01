"""Performance analytics Pydantic schemas."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ScoreBreakdownResponse(BaseModel):
    """Breakdown of performance score components."""
    timesheet_compliance: float = Field(description="Score from timesheet compliance (0-25)")
    jira_completion: float = Field(description="Score from Jira task completion (0-25)")
    kpi_progress: float = Field(description="Score from KPI/KRA progress (0-25)")
    work_consistency: float = Field(description="Score from work consistency (0-15)")
    manager_rating: float = Field(description="Score from manager rating (0-10)")
    total: float = Field(description="Total performance score (0-100)")


class WeeklyTrendItem(BaseModel):
    """Weekly trend data point."""
    week_start: str
    week_label: str
    hours: float
    target: float = 40.0


class WorkUtilizationResponse(BaseModel):
    """Work and utilization metrics."""
    total_hours_logged: float
    expected_hours: float
    average_hours_per_day: float
    days_worked: int
    underutilized_days: int
    overworked_days: int
    workload_status: str = Field(description="Healthy, Underutilised, or Overloaded")
    weekly_trend: List[WeeklyTrendItem] = []
    monthly_trend: List[WeeklyTrendItem] = []


class TimeUtilizationBySourceItem(BaseModel):
    """Time utilization breakdown item for pie chart."""
    source: str = Field(description="Source type: jira, calendar, teams_call, user_input, kpi_kra")
    source_label: str = Field(description="Human-readable label for the source")
    hours: float = Field(description="Total hours logged for this source")
    percentage: float = Field(description="Percentage of total hours")
    color: str = Field(description="Hex color for the chart segment")
    entry_count: int = Field(description="Number of entries for this source")


class TimeUtilizationBySourceResponse(BaseModel):
    """Time utilization breakdown by source for pie chart."""
    total_hours: float = Field(description="Total hours logged across all sources")
    breakdown: List[TimeUtilizationBySourceItem] = Field(description="Breakdown by source")
    period: str = Field(description="Time period: weekly, monthly, or all_time")
    start_date: str = Field(description="Start date of the period")
    end_date: str = Field(description="End date of the period")


class JiraProgressResponse(BaseModel):
    """Jira task progress metrics."""
    tasks_assigned: int
    tasks_completed: int
    completion_rate: float = Field(description="Percentage of tasks completed")
    story_points_total: float
    story_points_completed: float
    status: str = Field(description="On Track, At Risk, or Behind")
    ai_recommendation: Optional[str] = None


class KPIProgressResponse(BaseModel):
    """KPI/KRA progress metrics."""
    total_kpis: int
    completed_kpis: int
    mandatory_total: int
    mandatory_completed: int
    progress_percentage: float
    days_remaining: int
    deadline: Optional[str] = None
    status: str = Field(description="On Track, At Risk, or Overdue")
    ai_recommendation: Optional[str] = None


class CombinedProgressResponse(BaseModel):
    """Combined KRA, KPI, and Jira progress."""
    jira: JiraProgressResponse
    kpi: KPIProgressResponse
    overall_status: str
    ai_recommendations: List[str] = []


class AIFeedbackResponse(BaseModel):
    """AI-generated performance feedback."""
    summary: str
    ai_priority: Optional[str] = Field(
        default=None,
        description="One-sentence highlight of the single biggest opportunity right now.",
    )
    strengths: List[str] = []
    areas_for_attention: List[str] = []
    upcoming_risks: List[str] = []
    recommended_actions: List[str] = []


class NextActionResponse(BaseModel):
    """Recommended next action item."""
    priority: int
    category: str = Field(description="jira, timesheet, kpi, or workload")
    title: str
    description: str
    urgency: str = Field(description="low, medium, high, or critical")
    due_info: Optional[str] = None


class PerformanceDashboardResponse(BaseModel):
    """Complete performance dashboard data."""
    overall_score: float = Field(description="Overall performance score (0-100)")
    score_breakdown: ScoreBreakdownResponse
    work_utilization: WorkUtilizationResponse
    combined_progress: CombinedProgressResponse
    ai_feedback: AIFeedbackResponse
    next_actions: List[NextActionResponse] = []
    period: str = Field(description="weekly or monthly")
    generated_at: str


class PerformanceScoreResponse(BaseModel):
    """Simplified performance score response."""
    overall_score: float
    score_breakdown: ScoreBreakdownResponse
    period: str
    generated_at: str


class NextActionsResponse(BaseModel):
    """List of prioritized next actions."""
    actions: List[NextActionResponse]
    generated_at: str


class GenerateAIFeedbackRequest(BaseModel):
    """Request to generate AI feedback using LLM."""
    period: str = Field(default="monthly", description="Time period: weekly or monthly")


class GenerateAIFeedbackResponse(BaseModel):
    """Response containing LLM-generated AI feedback and next actions."""
    ai_feedback: AIFeedbackResponse
    next_actions: List[NextActionResponse]
    generated_at: str
    is_ai_generated: bool = Field(default=True, description="Indicates this was generated by LLM")
