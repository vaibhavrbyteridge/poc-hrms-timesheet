"""Performance analytics service.

Provides comprehensive performance metrics combining:
- Timesheet compliance
- Jira task completion
- KRA/KPI progress
- Work consistency
- Manager ratings
- AI-powered recommendations
"""

import logging
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
from dataclasses import dataclass, field

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.timesheet import TimesheetEntry
from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion

logger = logging.getLogger("app.services.performance")

# Constants
EXPECTED_HOURS_PER_DAY = 8.0
EXPECTED_HOURS_PER_WEEK = 40.0
EXPECTED_HOURS_PER_MONTH = 160.0
UNDERUTILIZED_THRESHOLD = 6.0  # hours
OVERWORKED_THRESHOLD = 10.0  # hours


@dataclass
class ScoreBreakdown:
    """Breakdown of performance score components."""
    timesheet_compliance: float = 0.0  # 0-25 points
    jira_completion: float = 0.0  # 0-25 points
    kpi_progress: float = 0.0  # 0-25 points
    work_consistency: float = 0.0  # 0-15 points
    manager_rating: float = 0.0  # 0-10 points
    total: float = 0.0


@dataclass
class WorkUtilization:
    """Work and utilization metrics."""
    total_hours_logged: float = 0.0
    expected_hours: float = 0.0
    average_hours_per_day: float = 0.0
    days_worked: int = 0
    underutilized_days: int = 0
    overworked_days: int = 0
    workload_status: str = "Healthy"
    weekly_trend: List[Dict[str, Any]] = field(default_factory=list)
    monthly_trend: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class JiraProgress:
    """Jira task progress metrics."""
    tasks_assigned: int = 0
    tasks_completed: int = 0
    completion_rate: float = 0.0
    story_points_total: float = 0.0
    story_points_completed: float = 0.0
    status: str = "On Track"
    ai_recommendation: Optional[str] = None


@dataclass
class KPIProgress:
    """KPI/KRA progress metrics."""
    total_kpis: int = 0
    completed_kpis: int = 0
    mandatory_total: int = 0
    mandatory_completed: int = 0
    progress_percentage: float = 0.0
    days_remaining: int = 0
    deadline: Optional[str] = None
    status: str = "On Track"
    ai_recommendation: Optional[str] = None


@dataclass
class CombinedProgress:
    """Combined KRA, KPI, and Jira progress."""
    jira: JiraProgress
    kpi: KPIProgress
    overall_status: str = "On Track"
    ai_recommendations: List[str] = field(default_factory=list)


@dataclass
class AIFeedback:
    """AI-generated performance feedback."""
    summary: str = ""
    ai_priority: Optional[str] = None
    strengths: List[str] = field(default_factory=list)
    areas_for_attention: List[str] = field(default_factory=list)
    upcoming_risks: List[str] = field(default_factory=list)
    recommended_actions: List[str] = field(default_factory=list)


@dataclass
class NextAction:
    """Recommended next action item."""
    priority: int = 1
    category: str = ""  # jira, timesheet, kpi, workload
    title: str = ""
    description: str = ""
    urgency: str = "medium"  # low, medium, high, critical
    due_info: Optional[str] = None


@dataclass
class PerformanceDashboard:
    """Complete performance dashboard data."""
    overall_score: float = 0.0
    score_breakdown: ScoreBreakdown = field(default_factory=ScoreBreakdown)
    work_utilization: WorkUtilization = field(default_factory=WorkUtilization)
    combined_progress: CombinedProgress = field(default_factory=lambda: CombinedProgress(
        jira=JiraProgress(), kpi=KPIProgress()
    ))
    ai_feedback: AIFeedback = field(default_factory=AIFeedback)
    next_actions: List[NextAction] = field(default_factory=list)
    period: str = "monthly"  # current period
    generated_at: str = ""


class PerformanceService:
    """Service for computing comprehensive performance analytics."""

    def __init__(
        self,
        db: AsyncSession,
        jira_tickets: Optional[List[Dict]] = None,
        manager_rating: float = 0.0
    ) -> None:
        self.db = db
        self.jira_tickets = jira_tickets or []
        self.manager_rating = manager_rating


    async def get_performance_dashboard(
        self, user_id: UUID, period: str = "monthly"
    ) -> PerformanceDashboard:
        """Get complete performance dashboard for a user.
        
        Args:
            user_id: The user's UUID.
            period: Time period - "weekly" or "monthly".
            
        Returns:
            Complete PerformanceDashboard with all metrics.
        """
        # Calculate date range based on period
        today = date.today()
        if period == "weekly":
            start_date = today - timedelta(days=today.weekday())
            end_date = today
            expected_days = min((today - start_date).days + 1, 5)
        else:  # monthly
            start_date = date(today.year, today.month, 1)
            end_date = today
            # Calculate working days in month so far
            expected_days = self._count_working_days(start_date, end_date)
        
        expected_hours = expected_days * EXPECTED_HOURS_PER_DAY
        
        # Gather all metrics
        work_util = await self._calculate_work_utilization(
            user_id, start_date, end_date, expected_hours
        )
        jira_progress = self._calculate_jira_progress()
        kpi_progress = await self._calculate_kpi_progress(user_id)
        
        # Calculate score breakdown
        score_breakdown = self._calculate_score_breakdown(
            work_util, jira_progress, kpi_progress
        )


        # Combine progress
        combined_progress = CombinedProgress(
            jira=jira_progress,
            kpi=kpi_progress,
            overall_status=self._determine_overall_status(jira_progress, kpi_progress),
            ai_recommendations=self._gather_recommendations(jira_progress, kpi_progress)
        )
        
        # Generate AI feedback
        ai_feedback = self._generate_ai_feedback(
            work_util, jira_progress, kpi_progress, score_breakdown
        )
        
        # Generate prioritized next actions
        next_actions = self._generate_next_actions(
            work_util, jira_progress, kpi_progress
        )
        
        return PerformanceDashboard(
            overall_score=score_breakdown.total,
            score_breakdown=score_breakdown,
            work_utilization=work_util,
            combined_progress=combined_progress,
            ai_feedback=ai_feedback,
            next_actions=next_actions,
            period=period,
            generated_at=datetime.utcnow().isoformat()
        )


    async def _calculate_work_utilization(
        self, user_id: UUID, start_date: date, end_date: date, expected_hours: float
    ) -> WorkUtilization:
        """Calculate work and utilization metrics from timesheet data."""
        # Query timesheet entries for the period
        query = select(TimesheetEntry).where(
            and_(
                TimesheetEntry.user_id == user_id,
                TimesheetEntry.entry_date >= start_date,
                TimesheetEntry.entry_date <= end_date
            )
        )
        result = await self.db.execute(query)
        entries = result.scalars().all()
        
        # Aggregate by day
        daily_hours: Dict[str, float] = {}
        total_hours = 0.0
        
        for entry in entries:
            day_key = entry.entry_date.isoformat()
            daily_hours[day_key] = daily_hours.get(day_key, 0.0) + float(entry.hours)
            total_hours += float(entry.hours)
        
        days_worked = len(daily_hours)
        avg_hours = total_hours / days_worked if days_worked > 0 else 0.0
        
        # Count under/over days
        underutilized_days = sum(1 for h in daily_hours.values() if h < UNDERUTILIZED_THRESHOLD)
        overworked_days = sum(1 for h in daily_hours.values() if h > OVERWORKED_THRESHOLD)


        # Determine workload status
        if overworked_days >= 3:
            workload_status = "Overloaded"
        elif underutilized_days >= 5 or total_hours < expected_hours * 0.6:
            workload_status = "Underutilised"
        else:
            workload_status = "Healthy"
        
        # Calculate weekly trend
        weekly_trend = self._calculate_weekly_trend(daily_hours, start_date, end_date)
        
        return WorkUtilization(
            total_hours_logged=round(total_hours, 1),
            expected_hours=expected_hours,
            average_hours_per_day=round(avg_hours, 1),
            days_worked=days_worked,
            underutilized_days=underutilized_days,
            overworked_days=overworked_days,
            workload_status=workload_status,
            weekly_trend=weekly_trend,
            monthly_trend=[]
        )


    def _calculate_weekly_trend(
        self, daily_hours: Dict[str, float], start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Calculate weekly hours trend."""
        weekly_hours: Dict[str, float] = {}
        
        for day_str, hours in daily_hours.items():
            day = date.fromisoformat(day_str)
            # Get week start (Monday)
            week_start = day - timedelta(days=day.weekday())
            week_key = week_start.isoformat()
            weekly_hours[week_key] = weekly_hours.get(week_key, 0.0) + hours
        
        # Sort and format
        trend = []
        for week_start_str in sorted(weekly_hours.keys()):
            week_start = date.fromisoformat(week_start_str)
            trend.append({
                "week_start": week_start_str,
                "week_label": week_start.strftime("%b %d"),
                "hours": round(weekly_hours[week_start_str], 1),
                "target": EXPECTED_HOURS_PER_WEEK
            })
        
        return trend


    def _calculate_jira_progress(self) -> JiraProgress:
        """Calculate Jira task completion metrics."""
        if not self.jira_tickets:
            return JiraProgress()
        
        total_tasks = len(self.jira_tickets)
        completed_statuses = {"Done", "Closed", "Resolved", "Complete"}
        
        completed_tasks = 0
        sp_total = 0.0
        sp_completed = 0.0
        
        for ticket in self.jira_tickets:
            status = ticket.get("status", "")
            sp = ticket.get("story_points") or 0.0
            sp_total += sp
            
            if status in completed_statuses:
                completed_tasks += 1
                sp_completed += sp
        
        completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        
        # Determine status
        if completion_rate >= 80:
            status = "On Track"
        elif completion_rate >= 50:
            status = "At Risk"
        else:
            status = "Behind"
        
        # AI recommendation if behind
        ai_rec = None
        if status == "Behind":
            pending = total_tasks - completed_tasks
            ai_rec = f"You have {pending} pending Jira tasks. Consider prioritizing high-impact tickets to improve completion rate."


        return JiraProgress(
            tasks_assigned=total_tasks,
            tasks_completed=completed_tasks,
            completion_rate=round(completion_rate, 1),
            story_points_total=sp_total,
            story_points_completed=sp_completed,
            status=status,
            ai_recommendation=ai_rec
        )

    async def _calculate_kpi_progress(self, user_id: UUID) -> KPIProgress:
        """Calculate KPI/KRA progress metrics."""
        today = date.today()
        
        # Get current active quarter
        query = select(KPIQuarter).where(
            and_(
                KPIQuarter.is_active == True,
                KPIQuarter.start_date <= today,
                KPIQuarter.end_date >= today
            )
        ).order_by(KPIQuarter.start_date.desc()).limit(1)
        
        result = await self.db.execute(query)
        quarter = result.scalar_one_or_none()
        
        if not quarter:
            return KPIProgress()


        # Get KPIs for this quarter
        kpi_query = select(KPIDefinition).where(KPIDefinition.quarter_id == quarter.id)
        kpi_result = await self.db.execute(kpi_query)
        kpis = kpi_result.scalars().all()
        
        if not kpis:
            return KPIProgress(
                deadline=quarter.end_date.isoformat(),
                days_remaining=(quarter.end_date - today).days
            )
        
        # Get user's completions
        kpi_ids = [kpi.id for kpi in kpis]
        completion_query = select(KPICompletion).where(
            and_(
                KPICompletion.kpi_id.in_(kpi_ids),
                KPICompletion.user_id == user_id,
                KPICompletion.is_completed == True
            )
        )
        completion_result = await self.db.execute(completion_query)
        completions = list(completion_result.scalars().all())
        
        total_kpis = len(kpis)
        completed_kpis = len(completions)
        mandatory_kpis = [k for k in kpis if k.is_mandatory]
        mandatory_total = len(mandatory_kpis)
        
        completed_kpi_ids = {c.kpi_id for c in completions}
        mandatory_completed = sum(1 for k in mandatory_kpis if k.id in completed_kpi_ids)


        progress_pct = (completed_kpis / total_kpis * 100) if total_kpis > 0 else 0
        days_remaining = (quarter.end_date - today).days
        
        # Time-based progress expectation
        total_days = (quarter.end_date - quarter.start_date).days
        days_elapsed = (today - quarter.start_date).days
        expected_pct = (days_elapsed / total_days * 100) if total_days > 0 else 0
        
        # Determine status
        if progress_pct >= expected_pct - 10:
            status = "On Track"
        elif progress_pct >= expected_pct - 30:
            status = "At Risk"
        else:
            status = "Overdue"
        
        # AI recommendation
        ai_rec = None
        if status in ("At Risk", "Overdue"):
            remaining_kpis = total_kpis - completed_kpis
            ai_rec = f"{remaining_kpis} KPIs remain with {days_remaining} days left. Focus on mandatory KPIs first."
        
        return KPIProgress(
            total_kpis=total_kpis,
            completed_kpis=completed_kpis,
            mandatory_total=mandatory_total,
            mandatory_completed=mandatory_completed,
            progress_percentage=round(progress_pct, 1),
            days_remaining=days_remaining,
            deadline=quarter.end_date.isoformat(),
            status=status,
            ai_recommendation=ai_rec
        )


    def _calculate_score_breakdown(
        self,
        work_util: WorkUtilization,
        jira_progress: JiraProgress,
        kpi_progress: KPIProgress
    ) -> ScoreBreakdown:
        """Calculate performance score with component breakdown."""
        # Timesheet compliance (25 points max)
        if work_util.expected_hours > 0:
            ts_ratio = min(work_util.total_hours_logged / work_util.expected_hours, 1.2)
            ts_score = ts_ratio * 20  # base up to 20
            # Bonus for consistency (no under/over days)
            consistency_bonus = max(0, 5 - work_util.underutilized_days - work_util.overworked_days)
            timesheet_score = min(ts_score + consistency_bonus, 25)
        else:
            timesheet_score = 0

        # Jira completion (25 points max)
        jira_score = (jira_progress.completion_rate / 100) * 25

        # KPI progress (25 points max)
        kpi_score = (kpi_progress.progress_percentage / 100) * 25

        # Work consistency (15 points max).
        # IMPORTANT: "no data" is NOT "perfect consistency". If the user logged
        # no work in the period, consistency is 0 — a full 15/15 must be EARNED
        # by actually working days, not by the absence of bad days.
        if work_util.days_worked <= 0 or work_util.total_hours_logged <= 0:
            consistency_score = 0.0
        else:
            consistency_score = 15.0
            if work_util.underutilized_days > 0:
                consistency_score -= min(work_util.underutilized_days * 2, 7)
            if work_util.overworked_days > 0:
                consistency_score -= min(work_util.overworked_days * 1.5, 5)
            consistency_score = max(consistency_score, 0)

        # Manager rating is NOT tracked in this POC. Rather than show a
        # misleading 0/10 (which implies the manager rated the employee zero),
        # we EXCLUDE it from scoring and redistribute its weight by scaling the
        # remaining 90 achievable points up to a 0-100 total. The manager_rating
        # field is reported as 0 but does not penalize the total.
        raw = timesheet_score + jira_score + kpi_score + consistency_score  # out of 90
        total = raw * (100.0 / 90.0)

        return ScoreBreakdown(
            timesheet_compliance=round(timesheet_score, 1),
            jira_completion=round(jira_score, 1),
            kpi_progress=round(kpi_score, 1),
            work_consistency=round(consistency_score, 1),
            manager_rating=0.0,
            total=round(min(total, 100.0), 1),
        )

    def _determine_overall_status(
        self, jira: JiraProgress, kpi: KPIProgress
    ) -> str:
        """Determine overall progress status."""
        statuses = [jira.status, kpi.status]
        if "Overdue" in statuses or "Behind" in statuses:
            return "At Risk"
        if "At Risk" in statuses:
            return "Needs Attention"
        return "On Track"

    def _gather_recommendations(
        self, jira: JiraProgress, kpi: KPIProgress
    ) -> List[str]:
        """Gather all AI recommendations."""
        recs = []
        if jira.ai_recommendation:
            recs.append(jira.ai_recommendation)
        if kpi.ai_recommendation:
            recs.append(kpi.ai_recommendation)
        return recs


    def _generate_ai_feedback(
        self,
        work_util: WorkUtilization,
        jira: JiraProgress,
        kpi: KPIProgress,
        score: ScoreBreakdown
    ) -> AIFeedback:
        """Generate comprehensive AI performance feedback."""
        # Performance summary
        if score.total >= 80:
            summary = "Excellent performance! You're exceeding expectations across most metrics."
        elif score.total >= 60:
            summary = "Good performance with room for improvement in some areas."
        elif score.total >= 40:
            summary = "Performance needs attention. Focus on the areas highlighted below."
        else:
            summary = "Performance is below expectations. Immediate action recommended."
        
        # Strengths
        strengths = []
        if score.timesheet_compliance >= 20:
            strengths.append("Consistent timesheet logging with good hours coverage")
        if score.jira_completion >= 20:
            strengths.append("Strong Jira task completion rate")
        if score.kpi_progress >= 20:
            strengths.append("On track with KPI/KRA objectives")
        if work_util.workload_status == "Healthy":
            strengths.append("Balanced workload distribution")
        if work_util.overworked_days == 0 and work_util.underutilized_days <= 2:
            strengths.append("Consistent daily work pattern")


        # Areas needing attention
        attention = []
        if score.timesheet_compliance < 15:
            gap = work_util.expected_hours - work_util.total_hours_logged
            attention.append(f"Timesheet hours are {gap:.1f}h below expected")
        if score.jira_completion < 15:
            pending = jira.tasks_assigned - jira.tasks_completed
            attention.append(f"{pending} Jira tasks still pending completion")
        if score.kpi_progress < 15:
            remaining = kpi.total_kpis - kpi.completed_kpis
            attention.append(f"{remaining} KPIs need to be completed")
        if work_util.workload_status == "Overloaded":
            attention.append("Workload appears high - consider discussing with manager")
        if work_util.workload_status == "Underutilised":
            attention.append("Hours logged are below expected - ensure all work is tracked")
        
        # Upcoming risks
        risks = []
        if kpi.days_remaining and kpi.days_remaining <= 14 and kpi.status != "On Track":
            risks.append(f"KPI deadline in {kpi.days_remaining} days with {kpi.total_kpis - kpi.completed_kpis} pending")
        if jira.status == "Behind":
            risks.append("Jira completion rate may impact sprint goals")
        if work_util.underutilized_days >= 3:
            risks.append("Multiple low-hour days may affect monthly targets")


        # Recommended actions
        actions = []
        if score.timesheet_compliance < 20:
            actions.append("Log remaining hours for incomplete days this week")
        if jira.tasks_assigned - jira.tasks_completed > 0:
            actions.append("Review and prioritize pending Jira tickets")
        if kpi.mandatory_total > kpi.mandatory_completed:
            actions.append("Focus on completing mandatory KPIs before optional ones")
        if not strengths:
            actions.append("Schedule a check-in with your manager to discuss workload")
        
        return AIFeedback(
            summary=summary,
            strengths=strengths if strengths else ["Keep building momentum!"],
            areas_for_attention=attention,
            upcoming_risks=risks,
            recommended_actions=actions if actions else ["Maintain your current pace"]
        )


    def _generate_next_actions(
        self,
        work_util: WorkUtilization,
        jira: JiraProgress,
        kpi: KPIProgress
    ) -> List[NextAction]:
        """Generate prioritized list of next actions."""
        actions: List[NextAction] = []
        priority = 1

        # Timesheet gap for the selected period (not "today" — we don't have a
        # per-day breakdown here, so we phrase it as a period gap, not a daily one).
        if work_util.total_hours_logged < work_util.expected_hours * 0.5:
            actions.append(NextAction(
                priority=priority,
                category="timesheet",
                title="Log Missing Timesheet Hours",
                description=f"You have a {work_util.expected_hours - work_util.total_hours_logged:.1f}h gap this period. Complete your timesheet entries.",
                urgency="high",
                due_info="This period"
            ))
            priority += 1


        # Pending Jira tasks
        pending_jira = jira.tasks_assigned - jira.tasks_completed
        if pending_jira > 0:
            urgency = "critical" if jira.status == "Behind" else "medium"
            actions.append(NextAction(
                priority=priority,
                category="jira",
                title=f"Complete Pending Jira Tasks ({pending_jira})",
                description=f"You have {pending_jira} tasks pending. Current completion: {jira.completion_rate:.0f}%",
                urgency=urgency,
                due_info="Sprint end"
            ))
            priority += 1
        
        # KPI deadlines
        if kpi.days_remaining and kpi.days_remaining <= 30:
            remaining_kpis = kpi.total_kpis - kpi.completed_kpis
            if remaining_kpis > 0:
                urgency = "critical" if kpi.days_remaining <= 7 else "high" if kpi.days_remaining <= 14 else "medium"
                actions.append(NextAction(
                    priority=priority,
                    category="kpi",
                    title=f"Complete KPIs ({remaining_kpis} remaining)",
                    description=f"Quarter ends in {kpi.days_remaining} days. {kpi.mandatory_total - kpi.mandatory_completed} mandatory KPIs pending.",
                    urgency=urgency,
                    due_info=f"{kpi.days_remaining} days left"
                ))
                priority += 1


        # Workload concerns
        if work_util.workload_status == "Overloaded":
            actions.append(NextAction(
                priority=priority,
                category="workload",
                title="Review Workload with Manager",
                description=f"You have {work_util.overworked_days} overworked days. Consider discussing workload balance.",
                urgency="medium"
            ))
            priority += 1
        
        # Sort by urgency then priority
        urgency_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        actions.sort(key=lambda x: (urgency_order.get(x.urgency, 3), x.priority))
        
        # Re-assign priority based on sort order
        for i, action in enumerate(actions):
            action.priority = i + 1
        
        return actions[:5]  # Return top 5 actions

    @staticmethod
    def _count_working_days(start: date, end: date) -> int:
        """Count working days (Mon-Fri) between two dates."""
        count = 0
        current = start
        while current <= end:
            if current.weekday() < 5:  # Monday = 0, Friday = 4
                count += 1
            current += timedelta(days=1)
        return count
