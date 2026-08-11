"""Tests for the response_generator node.

Tests cover:
- Autonomous pipeline response generation (summarise_day with analyzed_activities)
- Personalization with user's first name (Req 5.1)
- Meeting section formatting as bulleted list (Req 5.2)
- Development section formatting with ticket IDs (Req 5.3)
- Summary line with total and remaining hours (Req 5.4)
- Follow-up question for gap hours (Req 5.5)
- No generic chatbot language (Req 5.6)
- Adaptive Card generation when timesheet is complete (Req 6.4)
- Existing response_generation_node behavior preserved for non-autonomous intents
"""

import pytest

from app.agent.nodes.response_generator import (
    _build_adaptive_card,
    _format_development_section,
    _format_meetings_section,
    _format_summary_line,
    _generate_autonomous_response,
    _get_user_first_name,
    response_generation_node,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def sample_meetings():
    """Sample meeting activities."""
    return [
        {
            "source": "calendar",
            "category": "meeting",
            "description": "Sprint Planning",
            "hours": 1.0,
            "jira_ref": None,
            "confidence": "high",
            "note": None,
        },
        {
            "source": "teams",
            "category": "meeting",
            "description": "Design Review",
            "hours": 0.5,
            "jira_ref": None,
            "confidence": "high",
            "note": None,
        },
    ]


@pytest.fixture
def sample_dev_activities():
    """Sample development activities."""
    return [
        {
            "source": "jira",
            "category": "development",
            "description": "Implement login endpoint",
            "hours": 2.0,
            "jira_ref": "PROJ-123",
            "confidence": "high",
            "note": None,
        },
        {
            "source": "jira",
            "category": "development",
            "description": "Fix user validation bug",
            "hours": 4.0,
            "jira_ref": "PROJ-456",
            "confidence": "high",
            "note": None,
        },
    ]


@pytest.fixture
def complete_state(sample_meetings, sample_dev_activities):
    """State representing a complete timesheet (no gap)."""
    analyzed = sample_meetings + sample_dev_activities
    return {
        "user_id": "user-1",
        "message": "summarise my day",
        "intent": "summarise_day",
        "context": {},
        "conversation_history": [],
        "draft_entries": [],
        "confirmation_required": False,
        "user_confirmed": None,
        "response": "",
        "error": None,
        "tool_calls": [],
        "follow_up_count": 0,
        "missing_params": [],
        "target_date": "2024-01-15",
        "collection_plan": None,
        "jira_activities": [],
        "calendar_activities": [],
        "teams_activities": [],
        "analyzed_activities": analyzed,
        "total_meeting_hours": 1.5,
        "total_dev_hours": 6.0,
        "remaining_hours": 0.5,
        "is_timesheet_complete": False,
        "approved_entries": [],
        "submission_result": None,
        "agent_errors": [],
        "adaptive_card_payload": None,
        "user_preferences": {"first_name": "Alice"},
        "follow_up_activities": [],
    }


@pytest.fixture
def complete_timesheet_state(sample_meetings, sample_dev_activities):
    """State representing a fully complete timesheet (no remaining hours)."""
    analyzed = sample_meetings + sample_dev_activities
    return {
        "user_id": "user-1",
        "message": "summarise my day",
        "intent": "summarise_day",
        "context": {},
        "conversation_history": [],
        "draft_entries": [],
        "confirmation_required": False,
        "user_confirmed": None,
        "response": "",
        "error": None,
        "tool_calls": [],
        "follow_up_count": 0,
        "missing_params": [],
        "target_date": "2024-01-15",
        "collection_plan": None,
        "jira_activities": [],
        "calendar_activities": [],
        "teams_activities": [],
        "analyzed_activities": analyzed,
        "total_meeting_hours": 1.5,
        "total_dev_hours": 6.5,
        "remaining_hours": 0.0,
        "is_timesheet_complete": True,
        "approved_entries": [],
        "submission_result": None,
        "agent_errors": [],
        "adaptive_card_payload": None,
        "user_preferences": {"first_name": "Bob"},
        "follow_up_activities": [],
    }


# =============================================================================
# _get_user_first_name Tests (Req 5.1)
# =============================================================================


class TestGetUserFirstName:
    """Tests for extracting user's first name from state."""

    def test_from_user_preferences_first_name(self):
        """Should extract first_name from user_preferences."""
        state = {"user_preferences": {"first_name": "Alice"}, "context": {}}
        assert _get_user_first_name(state) == "Alice"

    def test_from_user_preferences_name(self):
        """Should extract name from user_preferences and return first part."""
        state = {"user_preferences": {"name": "Bob Smith"}, "context": {}}
        assert _get_user_first_name(state) == "Bob"

    def test_from_user_preferences_display_name(self):
        """Should extract display_name from user_preferences."""
        state = {"user_preferences": {"display_name": "Charlie"}, "context": {}}
        assert _get_user_first_name(state) == "Charlie"

    def test_from_context_user_info(self):
        """Should fall back to context user_info."""
        state = {
            "user_preferences": {},
            "context": {"user_info": {"first_name": "Diana"}},
        }
        assert _get_user_first_name(state) == "Diana"

    def test_returns_empty_when_no_name(self):
        """Should return empty string when no name is found."""
        state = {"user_preferences": {}, "context": {}}
        assert _get_user_first_name(state) == ""

    def test_none_preferences(self):
        """Should handle None user_preferences gracefully."""
        state = {"user_preferences": None, "context": None}
        assert _get_user_first_name(state) == ""


# =============================================================================
# _format_meetings_section Tests (Req 5.2)
# =============================================================================


class TestFormatMeetingsSection:
    """Tests for meeting section formatting."""

    def test_formats_meetings_with_header(self, sample_meetings):
        """Should include header with total hours."""
        text, total = _format_meetings_section(sample_meetings)
        assert "📅 **Meetings** (1.5h total):" in text
        assert total == 1.5

    def test_includes_each_meeting_as_bullet(self, sample_meetings):
        """Should include each meeting as a bullet point."""
        text, _ = _format_meetings_section(sample_meetings)
        assert "• Sprint Planning — 1.0h" in text
        assert "• Design Review — 0.5h" in text

    def test_empty_when_no_meetings(self):
        """Should return empty string and 0.0 when no meetings."""
        text, total = _format_meetings_section([])
        assert text == ""
        assert total == 0.0

    def test_ignores_non_meeting_activities(self, sample_dev_activities):
        """Should only include meeting category activities."""
        text, total = _format_meetings_section(sample_dev_activities)
        assert text == ""
        assert total == 0.0


# =============================================================================
# _format_development_section Tests (Req 5.3)
# =============================================================================


class TestFormatDevelopmentSection:
    """Tests for development section formatting."""

    def test_formats_dev_with_header(self, sample_dev_activities):
        """Should include header with total hours."""
        text, total = _format_development_section(sample_dev_activities)
        assert "🎫 **Development** (6.0h total):" in text
        assert total == 6.0

    def test_includes_ticket_ids(self, sample_dev_activities):
        """Should include Jira ticket IDs in brackets."""
        text, _ = _format_development_section(sample_dev_activities)
        assert "• [PROJ-123] Implement login endpoint — 2.0h" in text
        assert "• [PROJ-456] Fix user validation bug — 4.0h" in text

    def test_empty_when_no_dev_activities(self):
        """Should return empty string and 0.0 when no dev activities."""
        text, total = _format_development_section([])
        assert text == ""
        assert total == 0.0

    def test_handles_activity_without_jira_ref(self):
        """Should format without brackets when jira_ref is None."""
        activities = [
            {
                "category": "development",
                "description": "Generic task",
                "hours": 1.0,
                "jira_ref": None,
            }
        ]
        text, _ = _format_development_section(activities)
        assert "• Generic task — 1.0h" in text
        assert "[" not in text.split("\n")[1]  # No brackets in the bullet line

    def test_includes_code_review_activities(self):
        """Should include code_review category in development section."""
        activities = [
            {
                "category": "code_review",
                "description": "PR Review",
                "hours": 1.5,
                "jira_ref": "PROJ-789",
            }
        ]
        text, total = _format_development_section(activities)
        assert "• [PROJ-789] PR Review — 1.5h" in text
        assert total == 1.5


# =============================================================================
# _format_summary_line Tests (Req 5.4)
# =============================================================================


class TestFormatSummaryLine:
    """Tests for summary line formatting."""

    def test_includes_total_and_remaining(self):
        """Should include total identified and remaining hours."""
        line = _format_summary_line(1.5, 6.0, 0.5)
        assert "📊 **Total: 7.5h identified** | Remaining: 0.5h" == line

    def test_zero_remaining(self):
        """Should show 0.0h remaining when no gap."""
        line = _format_summary_line(2.0, 6.0, 0.0)
        assert "Remaining: 0.0h" in line

    def test_negative_remaining_shows_zero(self):
        """Should clamp negative remaining to 0.0."""
        line = _format_summary_line(2.0, 7.0, -1.0)
        assert "Remaining: 0.0h" in line


# =============================================================================
# _generate_autonomous_response Tests (Reqs 5.1-5.6, 6.4)
# =============================================================================


class TestGenerateAutonomousResponse:
    """Tests for the autonomous pipeline response generation."""

    def test_returns_none_for_non_summarise_intent(self):
        """Should return None when intent is not summarise_day."""
        state = {"intent": "create_entry", "analyzed_activities": []}
        assert _generate_autonomous_response(state) is None

    def test_returns_none_when_no_analyzed_activities(self):
        """Should return None when analyzed_activities is empty."""
        state = {"intent": "summarise_day", "analyzed_activities": []}
        assert _generate_autonomous_response(state) is None

    def test_addresses_user_by_name(self, complete_state):
        """Should address user by first name (Req 5.1)."""
        result = _generate_autonomous_response(complete_state)
        assert "Hi Alice" in result["response"]

    def test_includes_meetings_section(self, complete_state):
        """Should include formatted meetings section (Req 5.2)."""
        result = _generate_autonomous_response(complete_state)
        assert "📅 **Meetings**" in result["response"]
        assert "Sprint Planning" in result["response"]

    def test_includes_development_section(self, complete_state):
        """Should include formatted development section (Req 5.3)."""
        result = _generate_autonomous_response(complete_state)
        assert "🎫 **Development**" in result["response"]
        assert "[PROJ-123]" in result["response"]

    def test_includes_summary_line(self, complete_state):
        """Should include summary line (Req 5.4)."""
        result = _generate_autonomous_response(complete_state)
        assert "📊 **Total:" in result["response"]
        assert "Remaining:" in result["response"]

    def test_includes_followup_question_when_gap(self, complete_state):
        """Should include follow-up question when hours < daily target (Req 5.5)."""
        result = _generate_autonomous_response(complete_state)
        assert "unaccounted for" in result["response"]
        assert "What did you work on during that time?" in result["response"]

    def test_no_followup_when_complete(self, complete_timesheet_state):
        """Should not include follow-up question when timesheet is complete."""
        result = _generate_autonomous_response(complete_timesheet_state)
        assert "unaccounted for" not in result["response"]

    def test_no_adaptive_card_when_incomplete(self, complete_state):
        """Should not include adaptive_card_payload when timesheet is incomplete."""
        result = _generate_autonomous_response(complete_state)
        assert "adaptive_card_payload" not in result

    def test_adaptive_card_when_complete(self, complete_timesheet_state):
        """Should include adaptive_card_payload when timesheet is complete (Req 6.4)."""
        result = _generate_autonomous_response(complete_timesheet_state)
        assert "adaptive_card_payload" in result
        card = result["adaptive_card_payload"]
        assert card["type"] == "AdaptiveCard"
        assert card["version"] == "1.4"

    def test_fallback_greeting_when_no_name(self, complete_state):
        """Should use fallback greeting when no name available."""
        complete_state["user_preferences"] = {}
        result = _generate_autonomous_response(complete_state)
        assert "Here's your day summary:" in result["response"]


# =============================================================================
# _build_adaptive_card Tests (Req 6.4)
# =============================================================================


class TestBuildAdaptiveCard:
    """Tests for Adaptive Card generation."""

    def test_card_type_and_version(self, sample_meetings, sample_dev_activities):
        """Card should have correct type and version."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        assert card["type"] == "AdaptiveCard"
        assert card["version"] == "1.4"

    def test_card_has_four_actions(self, sample_meetings, sample_dev_activities):
        """Card should have exactly 4 action buttons."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        assert len(card["actions"]) == 4

    def test_card_action_types(self, sample_meetings, sample_dev_activities):
        """All actions should be Action.Submit."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        for action in card["actions"]:
            assert action["type"] == "Action.Submit"

    def test_card_action_data(self, sample_meetings, sample_dev_activities):
        """Actions should have approve, edit, reject, cancel data."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        action_data = [a["data"]["action"] for a in card["actions"]]
        assert "approve" in action_data
        assert "edit" in action_data
        assert "reject" in action_data
        assert "cancel" in action_data

    def test_card_action_titles(self, sample_meetings, sample_dev_activities):
        """Actions should have descriptive titles with emojis."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        titles = [a["title"] for a in card["actions"]]
        assert "✅ Approve" in titles
        assert "✏️ Edit" in titles
        assert "❌ Reject" in titles
        assert "🚫 Cancel" in titles

    def test_card_body_includes_greeting(self, sample_meetings, sample_dev_activities):
        """Card body should include personalized greeting."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        header = card["body"][0]
        assert "Alice" in header["text"]
        assert "ready for approval" in header["text"]

    def test_card_body_without_name(self, sample_meetings, sample_dev_activities):
        """Card body should work without a user name."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "")
        header = card["body"][0]
        assert "your timesheet is ready for approval!" in header["text"]

    def test_card_includes_total(self, sample_meetings, sample_dev_activities):
        """Card body should include total hours."""
        activities = sample_meetings + sample_dev_activities
        card = _build_adaptive_card(activities, 1.5, 6.0, "Alice")
        body_texts = [b["text"] for b in card["body"]]
        assert any("7.5h" in t for t in body_texts)


# =============================================================================
# response_generation_node Backward Compatibility Tests
# =============================================================================


class TestResponseGenerationNodeBackwardCompat:
    """Tests ensuring existing behavior is preserved for non-autonomous intents."""

    def test_error_state_returns_error_response(self):
        """Should return error message when error is set."""
        state = {"error": "Something went wrong", "intent": None, "response": ""}
        result = response_generation_node(state)
        assert "encountered an issue" in result["response"]

    def test_error_state_with_existing_response(self):
        """Should use existing response when error is set with a response."""
        state = {"error": "Error", "intent": None, "response": "Custom error msg"}
        result = response_generation_node(state)
        assert result["response"] == "Custom error msg"

    def test_unknown_intent_returns_help(self):
        """Should return help message for unknown intent."""
        state = {"error": None, "intent": "unknown", "response": ""}
        result = response_generation_node(state)
        assert "I can help you with" in result["response"]

    def test_normal_response_passthrough(self):
        """Should pass through response set by reasoning node."""
        state = {
            "error": None,
            "intent": "query_entries",
            "response": "Here are your entries.",
            "confirmation_required": False,
            "user_confirmed": None,
            "missing_params": [],
        }
        result = response_generation_node(state)
        assert result["response"] == "Here are your entries."

    def test_summarise_day_without_activities_uses_response(self):
        """Should use existing response when summarise_day but no analyzed_activities."""
        state = {
            "error": None,
            "intent": "summarise_day",
            "response": "Here's what I found for today.",
            "analyzed_activities": [],
            "confirmation_required": False,
            "user_confirmed": None,
            "missing_params": [],
        }
        result = response_generation_node(state)
        assert result["response"] == "Here's what I found for today."

    def test_fallback_response(self):
        """Should produce fallback when no response is set."""
        state = {
            "error": None,
            "intent": "general_question",
            "response": "",
            "confirmation_required": False,
            "user_confirmed": None,
            "missing_params": [],
            "draft_entries": [],
        }
        result = response_generation_node(state)
        assert "processed your request" in result["response"]
