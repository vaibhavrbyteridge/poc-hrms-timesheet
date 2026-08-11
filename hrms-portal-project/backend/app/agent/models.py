"""Activity data model definitions for the Autonomous Timesheet Management Agent.

These TypedDict classes define the structure of activity data flowing through the
multi-agent pipeline. Each model corresponds to a specific data source or processing
stage in the autonomous timesheet workflow.

Validates: Requirements 2.1, 3.2
"""

from typing import TypedDict


class JiraActivity(TypedDict):
    """Activity data retrieved from Jira for a specific day.

    Represents a Jira ticket assigned to the user that was updated on the
    requested day, including metadata needed for hour estimation.
    """

    ticket_id: str  # e.g., "PROJ-123"
    summary: str  # Ticket title
    story_points: float | None
    status: str  # "In Progress", "Done", etc.
    updated_at: str  # ISO datetime


class CalendarActivity(TypedDict):
    """Activity data retrieved from the user's calendar.

    Represents a calendar event for the requested day, including timing
    information used to compute meeting hours.
    """

    event_name: str
    start_time: str  # ISO datetime
    end_time: str  # ISO datetime
    attendees: list[str]
    is_all_day: bool


class TeamsActivity(TypedDict):
    """Activity data retrieved from Microsoft Teams meeting records.

    Represents a Teams meeting participation record for the requested day.
    """

    meeting_name: str
    duration_minutes: int
    start_time: str  # ISO datetime


class AnalyzedActivity(TypedDict):
    """An activity after categorization and hour estimation by the Reasoning Agent.

    This is the unified format after raw activities from all sources have been
    processed, categorized, deduplicated, and assigned estimated hours.
    """

    source: str  # "jira" | "calendar" | "teams" | "manual"
    category: str  # "meeting" | "development" | "code_review" | "manual_activity"
    description: str
    hours: float
    jira_ref: str | None
    confidence: str  # "high" | "medium" | "low"
    note: str | None  # e.g., "No story points - manual input needed"


class TimesheetDraft(TypedDict):
    """A timesheet entry ready for submission to the HRMS database.

    Represents an approved entry that will be persisted by the Submission Agent.
    """

    user_id: str
    entry_date: str  # ISO date
    project_name: str
    description: str
    jira_ref: str | None
    hours: float
    source: str  # "ai_agent"


class UserPreferences(TypedDict):
    """Stored user preferences for personalizing agent interactions.

    Persisted in Agent Memory to improve future timesheet sessions.
    """

    common_projects: list[str]
    typical_categories: list[str]
    preferred_format: str  # "detailed" | "concise"
    common_jira_tickets: list[str]


class ActivityPattern(TypedDict):
    """A recognized pattern from the user's historical timesheet entries.

    Used by the Reasoning Agent to proactively suggest activities and
    improve hour estimation accuracy.
    """

    description_pattern: str
    typical_hours: float
    frequency: int  # Number of times this pattern appeared
    last_used: str  # ISO date


class HistoricalEntry(TypedDict):
    """A historical timesheet entry used for similarity matching.

    Returned by Agent Memory when looking up past activities that are
    similar to a given description, enabling improved hour estimation.
    """

    description: str
    hours: float
    project_name: str
    frequency: int  # Number of times this entry appeared historically
    last_used: str  # ISO date


# Default story-point to hours mapping (Requirement 3.2)
# Configurable via environment variables or application settings.
DEFAULT_STORY_POINT_MAPPING: dict[float, float] = {
    0.5: 1.0,  # 0.5 SP → 1 hour
    1.0: 2.0,  # 1 SP → 2 hours
    2.0: 4.0,  # 2 SP → 4 hours
    3.0: 6.0,  # 3 SP → 6 hours
    5.0: 8.0,  # 5 SP → 8 hours
    8.0: 16.0,  # 8 SP → 16 hours
}
