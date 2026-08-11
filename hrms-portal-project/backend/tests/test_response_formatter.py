"""Tests for ResponseFormatter service.

Tests cover:
- format_text_response returns plain text BotFrameworkActivityResponse (Req 4.1)
- format_suggestions_response produces Adaptive Cards with approve/reject buttons (Req 4.3)
- format_follow_up_response includes follow-up as a distinct element (Req 4.4)
- build_timesheet_card generates correct Adaptive Card JSON structure (Property 6)
"""

import pytest

from app.services.response_formatter import ResponseFormatter
from app.schemas.teams_integration import BotFrameworkActivityResponse


@pytest.fixture
def formatter():
    """Create a ResponseFormatter instance."""
    return ResponseFormatter()


@pytest.fixture
def sample_suggestion():
    """Return a sample timesheet suggestion dict."""
    return {
        "entry_id": "entry-001",
        "project_name": "HRMS Portal",
        "description": "Implement login API endpoint",
        "hours": 3.5,
        "jira_ref": "HRMS-42",
    }


# =============================================================================
# format_text_response Tests (Req 4.1)
# =============================================================================


class TestFormatTextResponse:
    """Tests for format_text_response method."""

    def test_returns_bot_framework_activity_response(self, formatter):
        """Should return a BotFrameworkActivityResponse instance."""
        result = formatter.format_text_response("Hello")
        assert isinstance(result, BotFrameworkActivityResponse)

    def test_type_is_message(self, formatter):
        """Response type should be 'message'."""
        result = formatter.format_text_response("Hello")
        assert result.type == "message"

    def test_text_field_preserves_content(self, formatter):
        """Text field should contain the exact input text."""
        text = "Here is your timesheet summary for today."
        result = formatter.format_text_response(text)
        assert result.text == text

    def test_no_attachments(self, formatter):
        """Plain text response should have no attachments."""
        result = formatter.format_text_response("Simple text")
        assert result.attachments is None

    def test_empty_text(self, formatter):
        """Should handle empty string."""
        result = formatter.format_text_response("")
        assert result.text == ""


# =============================================================================
# format_suggestions_response Tests (Req 4.3)
# =============================================================================


class TestFormatSuggestionsResponse:
    """Tests for format_suggestions_response method."""

    def test_returns_bot_framework_activity_response(self, formatter, sample_suggestion):
        """Should return a BotFrameworkActivityResponse instance."""
        result = formatter.format_suggestions_response([sample_suggestion])
        assert isinstance(result, BotFrameworkActivityResponse)

    def test_type_is_message(self, formatter, sample_suggestion):
        """Response type should be 'message'."""
        result = formatter.format_suggestions_response([sample_suggestion])
        assert result.type == "message"

    def test_has_attachments(self, formatter, sample_suggestion):
        """Should produce attachments for suggestions."""
        result = formatter.format_suggestions_response([sample_suggestion])
        assert result.attachments is not None
        assert len(result.attachments) == 1

    def test_attachment_content_type(self, formatter, sample_suggestion):
        """Attachment contentType should be adaptive card."""
        result = formatter.format_suggestions_response([sample_suggestion])
        attachment = result.attachments[0]
        assert attachment["contentType"] == "application/vnd.microsoft.card.adaptive"

    def test_attachment_content_is_adaptive_card(self, formatter, sample_suggestion):
        """Attachment content should be a valid Adaptive Card structure."""
        result = formatter.format_suggestions_response([sample_suggestion])
        card = result.attachments[0]["content"]
        assert card["type"] == "AdaptiveCard"
        assert card["version"] == "1.5"
        assert "$schema" in card

    def test_multiple_suggestions_produce_multiple_cards(self, formatter):
        """Each suggestion should produce a separate Adaptive Card attachment."""
        suggestions = [
            {"entry_id": "e1", "project_name": "A", "description": "D1", "hours": 1, "jira_ref": "J-1"},
            {"entry_id": "e2", "project_name": "B", "description": "D2", "hours": 2, "jira_ref": "J-2"},
        ]
        result = formatter.format_suggestions_response(suggestions)
        assert len(result.attachments) == 2

    def test_card_has_exactly_two_actions(self, formatter, sample_suggestion):
        """Each card should have exactly two Action.Submit buttons."""
        result = formatter.format_suggestions_response([sample_suggestion])
        card = result.attachments[0]["content"]
        assert len(card["actions"]) == 2

    def test_card_actions_are_approve_and_reject(self, formatter, sample_suggestion):
        """The two actions should be approve and reject."""
        result = formatter.format_suggestions_response([sample_suggestion])
        card = result.attachments[0]["content"]
        actions = card["actions"]
        action_types = [a["data"]["action"] for a in actions]
        assert "approve" in action_types
        assert "reject" in action_types

    def test_card_actions_contain_entry_id(self, formatter, sample_suggestion):
        """Both actions should contain the entry_id in their data."""
        result = formatter.format_suggestions_response([sample_suggestion])
        card = result.attachments[0]["content"]
        for action in card["actions"]:
            assert action["data"]["entry_id"] == "entry-001"


# =============================================================================
# format_follow_up_response Tests (Req 4.4)
# =============================================================================


class TestFormatFollowUpResponse:
    """Tests for format_follow_up_response method."""

    def test_returns_bot_framework_activity_response(self, formatter):
        """Should return a BotFrameworkActivityResponse instance."""
        result = formatter.format_follow_up_response("Main text", "Would you like more?")
        assert isinstance(result, BotFrameworkActivityResponse)

    def test_type_is_message(self, formatter):
        """Response type should be 'message'."""
        result = formatter.format_follow_up_response("Main text", "Follow up?")
        assert result.type == "message"

    def test_text_field_contains_main_text(self, formatter):
        """Text field should contain the main response text."""
        result = formatter.format_follow_up_response("Your summary", "Anything else?")
        assert result.text == "Your summary"

    def test_follow_up_field_set(self, formatter):
        """follow_up field should contain the follow-up text."""
        result = formatter.format_follow_up_response("Main", "Want more details?")
        assert result.follow_up == "Want more details?"


# =============================================================================
# build_timesheet_card Tests (Property 6)
# =============================================================================


class TestBuildTimesheetCard:
    """Tests for build_timesheet_card method.

    Validates Property 6: For any timesheet suggestion containing project_name,
    description, hours, and jira_ref fields, the Response Formatter SHALL produce
    an Adaptive Card with a FactSet body containing all four fields AND exactly
    two Action.Submit buttons.
    """

    def test_card_has_schema(self, formatter, sample_suggestion):
        """Card should include $schema field."""
        card = formatter.build_timesheet_card(sample_suggestion)
        assert card["$schema"] == "http://adaptivecards.io/schemas/adaptive-card.json"

    def test_card_type_is_adaptive_card(self, formatter, sample_suggestion):
        """Card type should be AdaptiveCard."""
        card = formatter.build_timesheet_card(sample_suggestion)
        assert card["type"] == "AdaptiveCard"

    def test_card_version_is_1_5(self, formatter, sample_suggestion):
        """Card version should be 1.5."""
        card = formatter.build_timesheet_card(sample_suggestion)
        assert card["version"] == "1.5"

    def test_card_body_has_fact_set(self, formatter, sample_suggestion):
        """Card body should contain a FactSet element."""
        card = formatter.build_timesheet_card(sample_suggestion)
        assert any(el["type"] == "FactSet" for el in card["body"])

    def test_fact_set_contains_all_four_fields(self, formatter, sample_suggestion):
        """FactSet should contain project_name, description, hours, and jira_ref."""
        card = formatter.build_timesheet_card(sample_suggestion)
        fact_set = next(el for el in card["body"] if el["type"] == "FactSet")
        fact_values = [f["value"] for f in fact_set["facts"]]
        assert "HRMS Portal" in fact_values
        assert "Implement login API endpoint" in fact_values
        assert "3.5" in fact_values
        assert "HRMS-42" in fact_values

    def test_exactly_two_action_submit_buttons(self, formatter, sample_suggestion):
        """Card should have exactly two Action.Submit buttons."""
        card = formatter.build_timesheet_card(sample_suggestion)
        assert len(card["actions"]) == 2
        assert all(a["type"] == "Action.Submit" for a in card["actions"])

    def test_approve_action_structure(self, formatter, sample_suggestion):
        """Approve action should have correct data structure."""
        card = formatter.build_timesheet_card(sample_suggestion)
        approve_action = next(a for a in card["actions"] if a["data"]["action"] == "approve")
        assert approve_action["type"] == "Action.Submit"
        assert approve_action["data"]["entry_id"] == "entry-001"

    def test_reject_action_structure(self, formatter, sample_suggestion):
        """Reject action should have correct data structure."""
        card = formatter.build_timesheet_card(sample_suggestion)
        reject_action = next(a for a in card["actions"] if a["data"]["action"] == "reject")
        assert reject_action["type"] == "Action.Submit"
        assert reject_action["data"]["entry_id"] == "entry-001"

    def test_handles_missing_fields_gracefully(self, formatter):
        """Card should handle missing optional fields without raising."""
        suggestion = {"entry_id": "entry-partial"}
        card = formatter.build_timesheet_card(suggestion)
        assert card["type"] == "AdaptiveCard"
        assert len(card["actions"]) == 2

    def test_hours_converted_to_string(self, formatter):
        """Hours value should be converted to string in the FactSet."""
        suggestion = {
            "entry_id": "e1",
            "project_name": "P",
            "description": "D",
            "hours": 2.0,
            "jira_ref": "J-1",
        }
        card = formatter.build_timesheet_card(suggestion)
        fact_set = next(el for el in card["body"] if el["type"] == "FactSet")
        hours_fact = next(f for f in fact_set["facts"] if f["title"] == "Hours")
        assert hours_fact["value"] == "2.0"
