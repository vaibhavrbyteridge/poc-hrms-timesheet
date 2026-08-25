"""Unit tests for the follow-up response parsing in the Reasoning Agent.

Tests verify:
- Parsing distinct activities from free-text descriptions
- Extracting explicit hours from various input patterns
- Historical data usage for hour estimation
- Equal distribution of remaining hours when no explicit hours given
- Recalculation of totals after follow-up parsing

Requirements: 6.1, 6.2, 6.3, 8.5
"""

import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, ".")

from app.agent.nodes.reasoning_agent import (
    _parse_single_activity,
    _split_activities_text,
    parse_follow_up_response,
)


class TestSplitActivitiesText:
    """Tests for _split_activities_text helper function."""

    def test_single_activity(self):
        result = _split_activities_text("code review")
        assert result == ["code review"]

    def test_newline_separated(self):
        text = "code review\nbug fixing\ndocumentation"
        result = _split_activities_text(text)
        assert len(result) == 3
        assert "code review" in result
        assert "bug fixing" in result
        assert "documentation" in result

    def test_comma_separated(self):
        text = "code review, bug fixing, documentation"
        result = _split_activities_text(text)
        assert len(result) == 3

    def test_semicolon_separated(self):
        text = "code review; bug fixing; documentation"
        result = _split_activities_text(text)
        assert len(result) == 3

    def test_and_separated_with_hours(self):
        text = "code review for 2h and bug fixing for 1h"
        result = _split_activities_text(text)
        assert len(result) == 2

    def test_bullet_points(self):
        text = "- code review\n- bug fixing\n- documentation"
        result = _split_activities_text(text)
        assert len(result) == 3
        assert "code review" in result

    def test_numbered_list(self):
        text = "1. code review\n2. bug fixing\n3. documentation"
        result = _split_activities_text(text)
        assert len(result) == 3
        assert "code review" in result

    def test_empty_string(self):
        result = _split_activities_text("")
        assert result == []

    def test_whitespace_only(self):
        result = _split_activities_text("   \n  \n  ")
        assert result == []

    def test_mixed_separators(self):
        text = "code review - 2 hours\nbug fixing - 1 hour"
        result = _split_activities_text(text)
        assert len(result) == 2


class TestParseSingleActivity:
    """Tests for _parse_single_activity helper function."""

    def test_dash_pattern_with_hours(self):
        desc, hours = _parse_single_activity("code review - 2 hours")
        assert desc == "code review"
        assert hours == 2.0

    def test_dash_pattern_with_decimal_hours(self):
        desc, hours = _parse_single_activity("bug fixing - 1.5 hours")
        assert desc == "bug fixing"
        assert hours == 1.5

    def test_dash_pattern_with_h_suffix(self):
        desc, hours = _parse_single_activity("documentation - 2h")
        assert desc == "documentation"
        assert hours == 2.0

    def test_dash_pattern_with_hrs_suffix(self):
        desc, hours = _parse_single_activity("API design - 3 hrs")
        assert desc == "API design"
        assert hours == 3.0

    def test_worked_on_pattern(self):
        desc, hours = _parse_single_activity(
            "I worked on API design for 1.5 hours"
        )
        assert desc == "API design"
        assert hours == 1.5

    def test_worked_on_without_I(self):
        desc, hours = _parse_single_activity("worked on documentation for 2 hours")
        assert desc == "documentation"
        assert hours == 2.0

    def test_for_hours_pattern(self):
        desc, hours = _parse_single_activity("code review for 2 hours")
        assert desc == "code review"
        assert hours == 2.0

    def test_no_hours_returns_none(self):
        desc, hours = _parse_single_activity("code review")
        assert desc == "code review"
        assert hours is None

    def test_no_hours_strips_worked_on_prefix(self):
        desc, hours = _parse_single_activity("I worked on code review")
        assert desc == "code review"
        assert hours is None

    def test_generic_hours_at_end(self):
        desc, hours = _parse_single_activity("testing 3 hours")
        assert desc == "testing"
        assert hours == 3.0


class TestParseFollowUpResponse:
    """Tests for the parse_follow_up_response async function."""

    def _make_state(self, message: str, **overrides) -> dict:
        """Create a minimal test state dict."""
        state = {
            "user_id": "test-user-123",
            "message": message,
            "intent": "summarise_day",
            "context": {},
            "conversation_history": [],
            "draft_entries": [],
            "confirmation_required": False,
            "user_confirmed": None,
            "response": "",
            "error": None,
            "tool_calls": [],
            "follow_up_count": 1,
            "missing_params": [],
            "target_date": "2024-01-15",
            "collection_plan": None,
            "jira_activities": [],
            "calendar_activities": [],
            "teams_activities": [],
            "analyzed_activities": [],
            "total_meeting_hours": 2.0,
            "total_dev_hours": 4.0,
            "remaining_hours": 2.0,
            "is_timesheet_complete": False,
            "approved_entries": [],
            "submission_result": None,
            "agent_errors": [],
            "adaptive_card_payload": None,
            "user_preferences": None,
            "follow_up_activities": [],
        }
        state.update(overrides)
        return state

    @pytest.mark.asyncio
    async def test_parses_single_activity_with_hours(self):
        """Requirement 6.1: Parse distinct activities and assign hours."""
        state = self._make_state("code review - 2 hours")

        result = await parse_follow_up_response(state)

        assert len(result["follow_up_activities"]) == 1
        activity = result["follow_up_activities"][0]
        assert activity["description"] == "code review"
        assert activity["hours"] == 2.0
        assert activity["source"] == "user_input"
        assert activity["category"] == "manual_activity"

    @pytest.mark.asyncio
    async def test_parses_multiple_activities(self):
        """Requirement 6.1: Parse multiple distinct activities."""
        state = self._make_state(
            "code review - 1 hour\nbug fixing - 1 hour"
        )

        result = await parse_follow_up_response(state)

        assert len(result["follow_up_activities"]) == 2
        descriptions = [a["description"] for a in result["follow_up_activities"]]
        assert "code review" in descriptions
        assert "bug fixing" in descriptions

    @pytest.mark.asyncio
    async def test_recalculates_total_dev_hours(self):
        """Requirement 6.3: Recalculate totals after parsing follow-up."""
        state = self._make_state(
            "documentation - 2 hours",
            total_dev_hours=4.0,
            total_meeting_hours=2.0,
            remaining_hours=2.0,
        )

        result = await parse_follow_up_response(state)

        # total_dev_hours should be 4.0 (existing) + 2.0 (follow-up) = 6.0
        assert result["total_dev_hours"] == 6.0

    @pytest.mark.asyncio
    async def test_recalculates_remaining_hours(self):
        """Requirement 6.3: Remaining hours recalculated against daily target."""
        state = self._make_state(
            "documentation - 2 hours",
            total_dev_hours=4.0,
            total_meeting_hours=2.0,
            remaining_hours=2.0,
        )

        result = await parse_follow_up_response(state)

        # remaining = 8.0 - (2.0 meeting + 6.0 dev) = 0.0
        assert result["remaining_hours"] == 0.0

    @pytest.mark.asyncio
    async def test_empty_message_returns_empty(self):
        state = self._make_state("")

        result = await parse_follow_up_response(state)

        assert result["follow_up_activities"] == []
        assert result["total_dev_hours"] == 4.0  # unchanged
        assert result["remaining_hours"] == 2.0  # unchanged

    @pytest.mark.asyncio
    async def test_distributes_hours_equally_when_no_explicit_hours(self):
        """When no hours are mentioned, distribute remaining hours equally."""
        state = self._make_state(
            "code review, bug fixing",
            remaining_hours=4.0,
            total_dev_hours=2.0,
            total_meeting_hours=2.0,
        )

        result = await parse_follow_up_response(state)

        assert len(result["follow_up_activities"]) == 2
        # 4.0 remaining / 2 activities = 2.0 each
        for activity in result["follow_up_activities"]:
            assert activity["hours"] == 2.0
            assert activity["confidence"] == "low"

    @pytest.mark.asyncio
    async def test_uses_historical_data_for_estimation(self):
        """Requirement 8.5: Use memory service for historical estimation."""
        state = self._make_state(
            "code review",
            remaining_hours=2.0,
            total_dev_hours=4.0,
            total_meeting_hours=2.0,
        )

        mock_memory = AsyncMock()
        mock_memory.get_similar_activities.return_value = [
            {
                "description": "code review",
                "hours": 1.5,
                "project_name": "PROJ",
                "frequency": 5,
                "last_used": "2024-01-10",
            }
        ]

        result = await parse_follow_up_response(state, memory_service=mock_memory)

        assert len(result["follow_up_activities"]) == 1
        activity = result["follow_up_activities"][0]
        assert activity["hours"] == 1.5
        assert activity["confidence"] == "medium"
        assert "historical" in activity["note"].lower()

    @pytest.mark.asyncio
    async def test_explicit_hours_take_priority_over_historical(self):
        """Explicit hours in text should override historical estimation."""
        state = self._make_state(
            "code review - 3 hours",
            remaining_hours=4.0,
            total_dev_hours=2.0,
            total_meeting_hours=2.0,
        )

        mock_memory = AsyncMock()
        mock_memory.get_similar_activities.return_value = [
            {
                "description": "code review",
                "hours": 1.5,
                "project_name": "PROJ",
                "frequency": 5,
                "last_used": "2024-01-10",
            }
        ]

        result = await parse_follow_up_response(state, memory_service=mock_memory)

        activity = result["follow_up_activities"][0]
        # Should use explicit 3 hours, not historical 1.5
        assert activity["hours"] == 3.0
        assert activity["confidence"] == "high"

    @pytest.mark.asyncio
    async def test_mixed_explicit_and_no_hours(self):
        """Mix of activities with and without explicit hours."""
        state = self._make_state(
            "code review - 1 hour\nbug fixing",
            remaining_hours=3.0,
            total_dev_hours=3.0,
            total_meeting_hours=2.0,
        )

        result = await parse_follow_up_response(state)

        assert len(result["follow_up_activities"]) == 2
        hours_map = {
            a["description"]: a["hours"] for a in result["follow_up_activities"]
        }
        # code review gets explicit 1 hour
        assert hours_map["code review"] == 1.0
        # bug fixing gets remaining: 3.0 - 1.0 = 2.0
        assert hours_map["bug fixing"] == 2.0

    @pytest.mark.asyncio
    async def test_all_activities_have_user_input_source(self):
        """All follow-up activities should have source='user_input'."""
        state = self._make_state(
            "code review - 1h\nbug fixing - 2h\ndocumentation - 1h"
        )

        result = await parse_follow_up_response(state)

        for activity in result["follow_up_activities"]:
            assert activity["source"] == "user_input"
            assert activity["category"] == "manual_activity"

    @pytest.mark.asyncio
    async def test_returns_correct_state_keys(self):
        """The return dict must contain the expected state update keys."""
        state = self._make_state("code review - 2 hours")

        result = await parse_follow_up_response(state)

        assert "follow_up_activities" in result
        assert "total_dev_hours" in result
        assert "remaining_hours" in result

    @pytest.mark.asyncio
    async def test_memory_service_none_still_works(self):
        """When no memory service is provided, function still works."""
        state = self._make_state(
            "bug fixing",
            remaining_hours=2.0,
            total_dev_hours=4.0,
            total_meeting_hours=2.0,
        )

        result = await parse_follow_up_response(state, memory_service=None)

        assert len(result["follow_up_activities"]) == 1
        # Without history, assigns remaining hours
        assert result["follow_up_activities"][0]["hours"] == 2.0
        assert result["follow_up_activities"][0]["confidence"] == "low"

    @pytest.mark.asyncio
    async def test_worked_on_pattern_parsing(self):
        """'I worked on X for Y hours' pattern is parsed correctly."""
        state = self._make_state("I worked on API design for 1.5 hours")

        result = await parse_follow_up_response(state)

        assert len(result["follow_up_activities"]) == 1
        assert result["follow_up_activities"][0]["description"] == "API design"
        assert result["follow_up_activities"][0]["hours"] == 1.5
