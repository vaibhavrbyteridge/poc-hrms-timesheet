"""Tests for the BotFrameworkActivityResponse parsing logic in messages route.

Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 5.5
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.routes.messages import parse_bot_activity_response


class TestParseTextResponse:
    """Requirement 4.1: Plain text response handling."""

    def test_plain_text_response(self):
        """Text-only response is parsed as message_type 'text'."""
        response = {
            "type": "message",
            "text": "Hello! How can I help you today?",
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "text"
        assert messages[0]["content"] == "Hello! How can I help you today?"
        assert messages[0]["metadata"] is None

    def test_text_preserved_exactly(self):
        """Text content is preserved exactly without modification."""
        original_text = "  Here is your summary:\n- Item 1\n- Item 2  "
        response = {"type": "message", "text": original_text}
        messages = parse_bot_activity_response(response, "bot-001")
        assert messages[0]["content"] == original_text


class TestParseAdaptiveCardResponse:
    """Requirement 4.2: Adaptive Card response handling."""

    def test_adaptive_card_attachment(self):
        """Adaptive Card attachments are parsed with card in metadata."""
        card_content = {
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [{"type": "TextBlock", "text": "Hello"}],
        }
        response = {
            "type": "message",
            "text": "",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": card_content,
                }
            ],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "adaptive_card"
        assert messages[0]["metadata"]["card"] == card_content

    def test_multiple_adaptive_cards(self):
        """Multiple adaptive cards produce multiple messages."""
        card1 = {"type": "AdaptiveCard", "body": [{"type": "TextBlock", "text": "Card 1"}]}
        card2 = {"type": "AdaptiveCard", "body": [{"type": "TextBlock", "text": "Card 2"}]}
        response = {
            "type": "message",
            "text": "Here are your entries",
            "attachments": [
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card1},
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card2},
            ],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 2
        assert messages[0]["metadata"]["card"] == card1
        assert messages[1]["metadata"]["card"] == card2

    def test_text_with_adaptive_card_prioritizes_card(self):
        """When both text and adaptive card are present, card takes priority."""
        card_content = {"type": "AdaptiveCard", "body": []}
        response = {
            "type": "message",
            "text": "Some accompanying text",
            "attachments": [
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card_content}
            ],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        # Should produce one message (adaptive card), not two
        assert len(messages) == 1
        assert messages[0]["message_type"] == "adaptive_card"
        # Text is still accessible via content field
        assert messages[0]["content"] == "Some accompanying text"


class TestParseSuggestionsResponse:
    """Requirement 4.3: Suggestions displayed as interactive cards."""

    def test_suggestions_as_cards(self):
        """Suggestions are converted to Adaptive Cards with approve/reject buttons."""
        response = {
            "type": "message",
            "text": "Here are some suggestions:",
            "suggestions": ["Log 2 hours on PROJ-123", "Log 1 hour on PROJ-456"],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        # Text message + 2 suggestion cards
        assert len(messages) == 3
        # First is the text message
        assert messages[0]["message_type"] == "text"
        # Second and third are suggestion cards
        assert messages[1]["message_type"] == "adaptive_card"
        assert messages[2]["message_type"] == "adaptive_card"
        # Verify card has approve/reject actions
        card = messages[1]["metadata"]["card"]
        assert len(card["actions"]) == 2
        assert card["actions"][0]["title"] == "Approve"
        assert card["actions"][0]["data"]["action"] == "approve"
        assert card["actions"][1]["title"] == "Reject"
        assert card["actions"][1]["data"]["action"] == "reject"

    def test_suggestions_without_text(self):
        """Suggestions alone (no text) still produce cards."""
        response = {
            "type": "message",
            "suggestions": ["suggestion1"],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "adaptive_card"
        assert messages[0]["content"] == "suggestion1"


class TestParseFollowUpResponse:
    """Requirement 4.4: Follow-up field displayed as distinct message."""

    def test_follow_up_message(self):
        """Follow-up field produces a separate follow_up message."""
        response = {
            "type": "message",
            "text": "Entry saved successfully.",
            "follow_up": "Would you like to add another entry?",
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 2
        assert messages[0]["message_type"] == "text"
        assert messages[0]["content"] == "Entry saved successfully."
        assert messages[1]["message_type"] == "follow_up"
        assert messages[1]["content"] == "Would you like to add another entry?"

    def test_follow_up_only(self):
        """Response with only a follow_up field still produces content."""
        response = {
            "type": "message",
            "follow_up": "Anything else I can help with?",
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "follow_up"
        assert messages[0]["content"] == "Anything else I can help with?"


class TestParseUnrecognizedResponse:
    """Requirement 4.5: Unrecognized formats get generic error."""

    def test_invalid_type(self):
        """Response with non-'message' type produces error."""
        response = {"type": "event", "text": "something"}
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "error"
        assert "unexpected response format" in messages[0]["content"].lower()

    def test_none_response(self):
        """None response produces error."""
        messages = parse_bot_activity_response(None, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "error"

    def test_empty_message_response(self):
        """Response with type='message' but no content produces error."""
        response = {"type": "message"}
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "error"

    def test_non_dict_response(self):
        """Non-dict response produces error."""
        messages = parse_bot_activity_response("not a dict", "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "error"

    def test_empty_text_and_empty_attachments(self):
        """Message with empty text and empty attachments array produces error."""
        response = {"type": "message", "text": "", "attachments": []}
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "error"


class TestParseComplexResponse:
    """Test combinations of text, cards, suggestions, and follow-up."""

    def test_full_response_with_all_fields(self):
        """Response with text, suggestions, and follow_up produces multiple messages."""
        response = {
            "type": "message",
            "text": "Based on your calendar, here are some suggestions:",
            "suggestions": ["2h on PROJ-001"],
            "follow_up": "Should I submit these?",
        }
        messages = parse_bot_activity_response(response, "bot-001")
        # Text + 1 suggestion card + follow_up = 3 messages
        assert len(messages) == 3
        assert messages[0]["message_type"] == "text"
        assert messages[1]["message_type"] == "adaptive_card"
        assert messages[2]["message_type"] == "follow_up"

    def test_adaptive_card_with_follow_up(self):
        """Adaptive card attachment + follow_up produces two messages."""
        response = {
            "type": "message",
            "text": "",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {"type": "AdaptiveCard", "body": []},
                }
            ],
            "follow_up": "Need anything else?",
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 2
        assert messages[0]["message_type"] == "adaptive_card"
        assert messages[1]["message_type"] == "follow_up"

    def test_non_adaptive_attachments_ignored(self):
        """Non-adaptive card attachments don't trigger card handling."""
        response = {
            "type": "message",
            "text": "Here is an image",
            "attachments": [
                {"contentType": "image/png", "content": "base64data"}
            ],
        }
        messages = parse_bot_activity_response(response, "bot-001")
        assert len(messages) == 1
        assert messages[0]["message_type"] == "text"
        assert messages[0]["content"] == "Here is an image"
