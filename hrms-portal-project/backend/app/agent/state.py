"""Agent state definition for the LangGraph-based AI timesheet assistant.

The AgentState TypedDict defines all fields that flow through the graph nodes.
Each node reads relevant fields and returns a partial state update dict.
"""

from typing import Literal, TypedDict


class AgentState(TypedDict):
    """State schema for the LangGraph agent workflow.

    Fields:
        user_id: Authenticated user's identifier.
        message: The user's natural language input message.
        intent: Classified intent from the intent classification node.
        context: Retrieved external data (calendar events, Jira tickets, KPI data, etc.).
        conversation_history: Recent conversation messages for context.
        draft_entries: AI-suggested timesheet entries awaiting confirmation.
        confirmation_required: Whether the operation needs user confirmation.
        user_confirmed: User's confirmation response (None if not yet asked).
        response: Final response text to return to the user.
        error: Error message if something went wrong, None otherwise.
        tool_calls: Audit trail of tool invocations made during this request.
        follow_up_count: Number of consecutive follow-up questions asked.
        missing_params: List of parameter names still needed from the user.

        # Autonomous pipeline fields
        target_date: ISO date string for the requested day.
        collection_plan: Plan metadata from the Planner Agent.
        jira_activities: Raw Jira activity data collected by the Jira Agent.
        calendar_activities: Raw calendar activity data collected by the Calendar Agent.
        teams_activities: Raw Teams activity data collected by the Teams Agent.
        analyzed_activities: Categorized and estimated activities from the Reasoning Agent.
        total_meeting_hours: Sum of meeting durations in hours.
        total_dev_hours: Sum of development hours.
        remaining_hours: Gap against the daily target (Required_Daily_Hours - total hours).
        is_timesheet_complete: Whether the gap is <= 0 (timesheet fully accounted).
        approved_entries: Entries approved by the user for submission.
        submission_result: Result from the Submission Agent after persisting entries.
        agent_errors: Errors from individual sub-agents during pipeline execution.
        adaptive_card_payload: Adaptive Card JSON payload for Teams approval UI.
        user_preferences: Cached user preferences from agent memory.
        follow_up_activities: Activities parsed from user follow-up responses.
        
        # KPI/KRA fields
        kpi_data: KPI progress data including incomplete KPIs and reminders.
    """

    user_id: str
    message: str
    intent: (
        Literal[
            "create_entry",
            "query_entries",
            "update_entry",
            "summarise_day",
            "general_question",
            "unknown",
        ]
        | None
    )
    context: dict
    conversation_history: list[dict]
    draft_entries: list[dict]
    confirmation_required: bool
    user_confirmed: bool | None
    response: str
    error: str | None
    tool_calls: list[dict]
    follow_up_count: int
    missing_params: list[str]

    # Autonomous pipeline fields
    target_date: str | None
    collection_plan: dict | None
    jira_activities: list[dict]
    calendar_activities: list[dict]
    teams_activities: list[dict]
    analyzed_activities: list[dict]
    total_meeting_hours: float
    total_dev_hours: float
    remaining_hours: float
    is_timesheet_complete: bool
    approved_entries: list[dict]
    submission_result: dict | None
    agent_errors: list[dict]
    adaptive_card_payload: dict | None
    user_preferences: dict | None
    follow_up_activities: list[dict]
    
    # KPI/KRA fields
    kpi_data: dict | None
