"""Tests for the AI timesheet suggestion logic (summarise_day flow).

Validates Requirements 7.1, 7.2, 7.6, 7.7, 7.8:
- Activity retrieval combining calendar events and Jira tickets
- One draft entry per distinct activity with project name, description, duration
- Partial data handling (one source unavailable)
- Both sources unavailable → inform user and prompt manual entry
- No data found → prompt manual entry
"""

import pytest
from datetime import date

from app.agent.nodes.summarise_day import (
    generate_day_suggestions,
    _calculate_event_hours,
    _build_entry_from_event,
    _build_entry_from_ticket,
    _deduplicate_entries,
    _check_source_availability,
)


def _make_state(
    calendar_events=None,
    jira_tickets=None,
    timesheet_entries=None,
    tool_calls=None,
    user_id="test-user-123",
) -> dict:
    """Create a minimal AgentState dict for testing."""
    context = {}
    if calendar_events is not None:
        context["calendar_events"] = calendar_events
    if jira_tickets is not None:
        context["jira_tickets"] = jira_tickets
    if timesheet_entries is not None:
        context["timesheet_entries"] = timesheet_entries

    return {
        "user_id": user_id,
        "message": "What did I do today?",
        "intent": "summarise_day",
        "context": context,
        "conversation_history": [],
        "draft_entries": [],
        "confirmation_required": False,
        "user_confirmed": None,
        "response": "",
        "error": None,
        "tool_calls": tool_calls or [],
        "follow_up_count": 0,
        "missing_params": [],
    }


# --- Tests for _calculate_event_hours ---


class TestCalculateEventHours:
    """Tests for calendar event duration calculation."""

    def test_valid_iso_times(self):
        """Should compute duration from ISO format timestamps."""
        event = {
            "start_time": "2024-01-15T09:00:00+00:00",
            "end_time": "2024-01-15T10:30:00+00:00",
        }
        assert _calculate_event_hours(event) == 1.5

    def test_missing_start_time_returns_default(self):
        """Should return default hours when start_time is missing."""
        event = {"end_time": "2024-01-15T10:00:00+00:00"}
        assert _calculate_event_hours(event) == 1.0

    def test_missing_end_time_returns_default(self):
        """Should return default hours when end_time is missing."""
        event = {"start_time": "2024-01-15T09:00:00+00:00"}
        assert _calculate_event_hours(event) == 1.0

    def test_minimum_duration(self):
        """Should enforce minimum of 0.25 hours."""
        event = {
            "start_time": "2024-01-15T09:00:00+00:00",
            "end_time": "2024-01-15T09:05:00+00:00",  # 5 minutes
        }
        assert _calculate_event_hours(event) == 0.25

    def test_unparseable_times_returns_default(self):
        """Should return default for unparseable time strings."""
        event = {"start_time": "invalid", "end_time": "also-invalid"}
        assert _calculate_event_hours(event) == 1.0

    def test_utc_z_suffix(self):
        """Should handle Z suffix (UTC) in timestamps."""
        event = {
            "start_time": "2024-01-15T14:00:00Z",
            "end_time": "2024-01-15T15:00:00Z",
        }
        assert _calculate_event_hours(event) == 1.0


# --- Tests for _build_entry_from_event ---


class TestBuildEntryFromEvent:
    """Tests for building draft entries from calendar events."""

    def test_basic_event(self):
        """Should create entry with event name as description."""
        event = {
            "name": "Sprint Planning",
            "start_time": "2024-01-15T10:00:00Z",
            "end_time": "2024-01-15T11:00:00Z",
            "attendees": [],
        }
        entry = _build_entry_from_event(event)
        assert entry["description"] == "Sprint Planning"
        assert entry["hours"] == 1.0
        assert entry["project_name"] == "Meeting"
        assert entry["source"] == "calendar"
        assert entry["jira_ref"] is None

    def test_event_with_attendees(self):
        """Should include attendee names in description."""
        event = {
            "name": "Design Review",
            "start_time": "2024-01-15T14:00:00Z",
            "end_time": "2024-01-15T15:00:00Z",
            "attendees": [
                {"name": "Alice", "email": "alice@example.com"},
                {"name": "Bob", "email": "bob@example.com"},
            ],
        }
        entry = _build_entry_from_event(event)
        assert "Alice" in entry["description"]
        assert "Bob" in entry["description"]
        assert "Design Review" in entry["description"]

    def test_event_with_many_attendees_truncates(self):
        """Should show first 3 attendees and +N others."""
        event = {
            "name": "All Hands",
            "start_time": "2024-01-15T09:00:00Z",
            "end_time": "2024-01-15T10:00:00Z",
            "attendees": [
                {"name": f"Person {i}"} for i in range(6)
            ],
        }
        entry = _build_entry_from_event(event)
        assert "+3 others" in entry["description"]

    def test_event_with_string_attendees(self):
        """Should handle attendees as plain strings."""
        event = {
            "name": "Standup",
            "start_time": "2024-01-15T09:00:00Z",
            "end_time": "2024-01-15T09:15:00Z",
            "attendees": ["alice@example.com", "bob@example.com"],
        }
        entry = _build_entry_from_event(event)
        assert "alice@example.com" in entry["description"]


# --- Tests for _build_entry_from_ticket ---


class TestBuildEntryFromTicket:
    """Tests for building draft entries from Jira tickets."""

    def test_basic_ticket(self):
        """Should create entry with ticket data."""
        ticket = {
            "ticket_id": "DEV-123",
            "summary": "Implement login page",
            "story_points": 3,
            "status": "In Progress",
            "sprint_name": "Sprint 42",
        }
        entry = _build_entry_from_ticket(ticket)
        assert entry["jira_ref"] == "DEV-123"
        assert entry["description"] == "Implement login page"
        assert entry["project_name"] == "Sprint 42"
        assert entry["source"] == "jira"
        assert entry["hours"] == 1.5  # 3 * 0.5

    def test_ticket_without_story_points(self):
        """Should use default hours when story_points is missing."""
        ticket = {
            "ticket_id": "PROJ-456",
            "summary": "Bug fix",
            "story_points": None,
            "status": "To Do",
            "sprint_name": "",
        }
        entry = _build_entry_from_ticket(ticket)
        assert entry["hours"] == 1.0  # DEFAULT_TICKET_HOURS
        assert entry["project_name"] == "PROJ"  # Falls back to ticket prefix

    def test_ticket_with_zero_story_points(self):
        """Should use default hours when story_points is 0."""
        ticket = {
            "ticket_id": "DEV-1",
            "summary": "Quick fix",
            "story_points": 0,
            "status": "Done",
            "sprint_name": "Sprint 10",
        }
        entry = _build_entry_from_ticket(ticket)
        assert entry["hours"] == 1.0

    def test_ticket_hours_capped_at_8(self):
        """Should cap estimated hours at 8 for large story points."""
        ticket = {
            "ticket_id": "DEV-99",
            "summary": "Large feature",
            "story_points": 21,
            "status": "In Progress",
            "sprint_name": "Sprint 5",
        }
        entry = _build_entry_from_ticket(ticket)
        assert entry["hours"] == 8.0


# --- Tests for _deduplicate_entries ---


class TestDeduplicateEntries:
    """Tests for deduplication logic."""

    def test_no_duplicates_unchanged(self):
        """Should not modify a list with no duplicates."""
        entries = [
            {"jira_ref": "DEV-1", "description": "Task 1", "hours": 1.0},
            {"jira_ref": "DEV-2", "description": "Task 2", "hours": 2.0},
        ]
        result = _deduplicate_entries(entries)
        assert len(result) == 2

    def test_duplicate_jira_ref_keeps_higher_hours(self):
        """Should keep the entry with higher hours for duplicate jira_ref."""
        entries = [
            {"jira_ref": "DEV-1", "description": "From calendar", "hours": 1.5},
            {"jira_ref": "DEV-1", "description": "From Jira", "hours": 2.0},
        ]
        result = _deduplicate_entries(entries)
        assert len(result) == 1
        assert result[0]["hours"] == 2.0

    def test_duplicate_description_merges(self):
        """Should merge entries with identical descriptions."""
        entries = [
            {"jira_ref": None, "description": "Sprint Planning", "hours": 1.0},
            {"jira_ref": "DEV-5", "description": "Sprint Planning", "hours": 1.0},
        ]
        result = _deduplicate_entries(entries)
        assert len(result) == 1
        # Should prefer the one with jira_ref
        assert result[0]["jira_ref"] == "DEV-5"

    def test_empty_list(self):
        """Should handle empty input."""
        assert _deduplicate_entries([]) == []


# --- Tests for _check_source_availability ---


class TestCheckSourceAvailability:
    """Tests for source availability checking."""

    def test_both_available(self):
        """Should report both available when no failures."""
        tool_calls = [
            {"tool": "get_calendar_events", "status": "success"},
            {"tool": "get_jira_tickets", "status": "success"},
        ]
        result = _check_source_availability({}, tool_calls)
        assert result["calendar_available"] is True
        assert result["jira_available"] is True

    def test_calendar_failed(self):
        """Should detect calendar failure."""
        tool_calls = [
            {"tool": "get_calendar_events", "status": "failed", "error": "Timeout"},
            {"tool": "get_jira_tickets", "status": "success"},
        ]
        result = _check_source_availability({}, tool_calls)
        assert result["calendar_available"] is False
        assert result["jira_available"] is True
        assert result["calendar_failed_reason"] == "Timeout"

    def test_jira_failed(self):
        """Should detect Jira failure."""
        tool_calls = [
            {"tool": "get_calendar_events", "status": "success"},
            {"tool": "get_jira_tickets", "status": "failed", "error": "Rate limited"},
        ]
        result = _check_source_availability({}, tool_calls)
        assert result["calendar_available"] is True
        assert result["jira_available"] is False
        assert result["jira_failed_reason"] == "Rate limited"

    def test_both_failed(self):
        """Should detect both sources failing."""
        tool_calls = [
            {"tool": "get_calendar_events", "status": "failed", "error": "Auth error"},
            {"tool": "get_jira_tickets", "status": "failed", "error": "Network error"},
        ]
        result = _check_source_availability({}, tool_calls)
        assert result["calendar_available"] is False
        assert result["jira_available"] is False


# --- Tests for generate_day_suggestions (integration) ---


class TestGenerateDaySuggestions:
    """Integration tests for the full suggestion generation flow."""

    def test_both_sources_with_data(self):
        """Req 7.1: Should generate entries from both calendar and Jira."""
        state = _make_state(
            calendar_events=[
                {
                    "name": "Sprint Planning",
                    "start_time": "2024-01-15T09:00:00Z",
                    "end_time": "2024-01-15T10:00:00Z",
                    "attendees": [],
                },
            ],
            jira_tickets=[
                {
                    "ticket_id": "DEV-100",
                    "summary": "Implement API endpoint",
                    "story_points": 2,
                    "status": "In Progress",
                    "sprint_name": "Sprint 42",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is True
        assert len(result["draft_entries"]) == 2
        assert result["follow_up_count"] == 0
        assert result["missing_params"] == []
        # Check each entry has required fields (Req 7.2)
        for entry in result["draft_entries"]:
            assert "project_name" in entry
            assert "description" in entry
            assert "hours" in entry
            assert entry["source"] in ("jira", "calendar", "teams_call", "user_input", "kpi_kra")
            assert "entry_date" in entry

    def test_no_data_from_either_source(self):
        """Req 7.6: Should prompt manual entry when no activities found."""
        state = _make_state(
            calendar_events=[],
            jira_tickets=[],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is False
        assert result["draft_entries"] == []
        assert "didn't find any" in result["response"].lower() or "no" in result["response"].lower()
        assert "describe" in result["response"].lower() or "manual" in result["response"].lower()

    def test_calendar_unavailable_jira_has_data(self):
        """Req 7.7: Should use Jira data and notify about calendar unavailability."""
        state = _make_state(
            calendar_events=[],
            jira_tickets=[
                {
                    "ticket_id": "PROJ-55",
                    "summary": "Fix bug",
                    "story_points": 1,
                    "status": "Done",
                    "sprint_name": "Sprint 3",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "failed", "error": "Service unavailable"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is True
        assert len(result["draft_entries"]) == 1
        assert "calendar" in result["response"].lower()
        assert "unavailable" in result["response"].lower() or "jira" in result["response"].lower()

    def test_jira_unavailable_calendar_has_data(self):
        """Req 7.7: Should use calendar data and notify about Jira unavailability."""
        state = _make_state(
            calendar_events=[
                {
                    "name": "Team Standup",
                    "start_time": "2024-01-15T09:00:00Z",
                    "end_time": "2024-01-15T09:15:00Z",
                    "attendees": [],
                },
            ],
            jira_tickets=[],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "failed", "error": "Rate limited"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is True
        assert len(result["draft_entries"]) == 1
        assert "jira" in result["response"].lower()
        assert "unavailable" in result["response"].lower() or "calendar" in result["response"].lower()

    def test_both_sources_unavailable(self):
        """Req 7.8: Should inform user and prompt retry or manual entry."""
        state = _make_state(
            calendar_events=[],
            jira_tickets=[],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "failed", "error": "Network error"},
                {"tool": "get_jira_tickets", "status": "failed", "error": "Timeout"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is False
        assert result["draft_entries"] == []
        response_lower = result["response"].lower()
        assert "unavailable" in response_lower or "unable" in response_lower
        assert "try again" in response_lower or "manually" in response_lower

    def test_entries_have_today_date(self):
        """All draft entries should have entry_date set to today."""
        state = _make_state(
            calendar_events=[
                {
                    "name": "Meeting",
                    "start_time": "2024-01-15T09:00:00Z",
                    "end_time": "2024-01-15T10:00:00Z",
                    "attendees": [],
                },
            ],
            jira_tickets=[],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        today_str = date.today().isoformat()
        for entry in result["draft_entries"]:
            assert entry["entry_date"] == today_str

    def test_multiple_events_generates_multiple_entries(self):
        """Req 7.1: Should generate one draft per distinct activity."""
        state = _make_state(
            calendar_events=[
                {
                    "name": "Standup",
                    "start_time": "2024-01-15T09:00:00Z",
                    "end_time": "2024-01-15T09:15:00Z",
                    "attendees": [],
                },
                {
                    "name": "Code Review",
                    "start_time": "2024-01-15T11:00:00Z",
                    "end_time": "2024-01-15T12:00:00Z",
                    "attendees": [],
                },
            ],
            jira_tickets=[
                {
                    "ticket_id": "DEV-1",
                    "summary": "Feature A",
                    "story_points": 2,
                    "status": "In Progress",
                    "sprint_name": "Sprint 1",
                },
                {
                    "ticket_id": "DEV-2",
                    "summary": "Feature B",
                    "story_points": 3,
                    "status": "In Progress",
                    "sprint_name": "Sprint 1",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        assert result["confirmation_required"] is True
        assert len(result["draft_entries"]) == 4

    def test_response_includes_project_and_duration(self):
        """Req 7.2: Response should include project name, description, and duration."""
        state = _make_state(
            calendar_events=[],
            jira_tickets=[
                {
                    "ticket_id": "PROJ-10",
                    "summary": "Update docs",
                    "story_points": 1,
                    "status": "Done",
                    "sprint_name": "Sprint 5",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        response = result["response"]
        # Should contain project name
        assert "Sprint 5" in response
        # Should contain jira reference
        assert "PROJ-10" in response
        # Should contain description
        assert "Update docs" in response
        # Should contain hours
        assert "0.5h" in response

    def test_deduplication_across_sources(self):
        """Should deduplicate entries with the same jira_ref."""
        state = _make_state(
            calendar_events=[
                {
                    "name": "DEV-123 Planning",
                    "start_time": "2024-01-15T09:00:00Z",
                    "end_time": "2024-01-15T10:00:00Z",
                    "attendees": [],
                },
            ],
            jira_tickets=[
                {
                    "ticket_id": "DEV-123",
                    "summary": "DEV-123 Planning",
                    "story_points": 2,
                    "status": "In Progress",
                    "sprint_name": "Sprint 1",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        # Calendar event has no jira_ref, Jira ticket does have one
        # Description dedup should merge them if descriptions match
        descriptions = [e["description"].lower() for e in result["draft_entries"]]
        # They should have been deduped since descriptions are the same
        assert len(result["draft_entries"]) == 1

    def test_partial_data_one_source_empty_no_notification(self):
        """When source succeeds but returns empty data, no notification about unavailability."""
        state = _make_state(
            calendar_events=[],
            jira_tickets=[
                {
                    "ticket_id": "DEV-1",
                    "summary": "Work item",
                    "story_points": 2,
                    "status": "Done",
                    "sprint_name": "Sprint 1",
                },
            ],
            tool_calls=[
                {"tool": "get_calendar_events", "status": "success"},
                {"tool": "get_jira_tickets", "status": "success"},
            ],
        )

        result = generate_day_suggestions(state)

        # Both tools succeeded, so no "unavailable" notifications
        assert "unavailable" not in result["response"].lower()
        assert result["confirmation_required"] is True
