"""Strands tools for the HRMS Timesheet Assistant.

These tools are thin wrappers around existing services. They provide
the interface for the Strands agent to interact with external systems
while keeping business logic in the service layer.

Security: All tools retrieve user_id from the secure UserContext,
not from LLM-provided parameters.
"""

from app.agent.strands.tools.jira_tools import get_jira_tickets
from app.agent.strands.tools.calendar_tools import get_calendar_events
from app.agent.strands.tools.teams_tools import get_teams_meetings
from app.agent.strands.tools.task_tools import (
    get_active_tasks,
    get_completed_tasks,
    create_manual_task,
    complete_task,
    update_task_hours,
    refresh_tasks,
)
from app.agent.strands.tools.timesheet_tools import (
    retrieve_timesheet,
    log_tasks_to_timesheet,
    log_specific_to_timesheet,
    delete_from_timesheet,
    delete_all_from_timesheet,
)
from app.agent.strands.tools.kpi_tools import retrieve_kpi_data
from app.agent.strands.tools.email_tools import (
    get_today_emails,
    get_week_emails,
)
from app.agent.strands.tools.work_tools import (
    get_today_utilisation,
    get_today_work,
    get_daily_summary,
    get_remaining_work,
    record_work,
    log_completed_work_to_timesheet,
)
from app.agent.strands.tools.sync_tools import (
    sync_jira,
    sync_outlook,
    sync_calendar,
)

# All tools to be registered with the Strands agent
ALL_TOOLS = [
    # Read tools
    get_jira_tickets,
    get_calendar_events,
    get_teams_meetings,
    get_active_tasks,
    get_completed_tasks,
    retrieve_timesheet,
    retrieve_kpi_data,
    get_today_emails,
    get_week_emails,
    get_today_utilisation,
    get_today_work,
    get_daily_summary,
    get_remaining_work,
    # Write tools (require confirmation)
    create_manual_task,
    complete_task,
    update_task_hours,
    record_work,
    log_completed_work_to_timesheet,
    log_tasks_to_timesheet,
    log_specific_to_timesheet,
    delete_from_timesheet,
    delete_all_from_timesheet,
    refresh_tasks,
    # Sync tools
    sync_jira,
    sync_outlook,
    sync_calendar,
]

__all__ = [
    "get_jira_tickets",
    "get_calendar_events",
    "get_teams_meetings",
    "get_active_tasks",
    "get_completed_tasks",
    "retrieve_timesheet",
    "retrieve_kpi_data",
    "get_today_emails",
    "get_week_emails",
    "get_today_utilisation",
    "get_today_work",
    "get_daily_summary",
    "get_remaining_work",
    "create_manual_task",
    "complete_task",
    "update_task_hours",
    "record_work",
    "log_completed_work_to_timesheet",
    "log_tasks_to_timesheet",
    "log_specific_to_timesheet",
    "delete_from_timesheet",
    "delete_all_from_timesheet",
    "refresh_tasks",
    "sync_jira",
    "sync_outlook",
    "sync_calendar",
    "ALL_TOOLS",
]
