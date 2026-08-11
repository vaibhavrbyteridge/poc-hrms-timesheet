"""Unit tests for the intent classification node.

Tests verify:
- _parse_intent correctly maps LLM responses to valid intents
- classify_intent_node returns correct state updates for each intent
- Unknown/unrecognised intents produce help message (Req 6.3)
- Groq errors result in graceful degradation to 'unknown' (Req 14.1)
- Empty messages are handled correctly
"""

import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, ".")

from app.agent.nodes.intent_classifier import (
    HELP_MESSAGE,
    VALID_INTENTS,
    _parse_intent,
    classify_intent_node,
)
from app.agent.state import AgentState


def _make_state(**overrides) -> AgentState:
    """Create a default AgentState with optional overrides."""
    defaults: AgentState = {
        "user_id": "test-user-123",
        "message": "test message",
        "intent": None,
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
    }
    defaults.update(overrides)
    return defaults


class TestParseIntent:
    """Tests for the _parse_intent helper function."""

    def test_valid_intents_are_parsed_correctly(self):
        for intent in VALID_INTENTS:
            assert _parse_intent(intent) == intent

    def test_case_insensitive_parsing(self):
        assert _parse_intent("CREATE_ENTRY") == "create_entry"
        assert _parse_intent("Query_Entries") == "query_entries"
        assert _parse_intent("SUMMARISE_DAY") == "summarise_day"

    def test_strips_whitespace(self):
        assert _parse_intent("  create_entry  ") == "create_entry"
        assert _parse_intent("\nquery_entries\n") == "query_entries"

    def test_strips_quotes(self):
        assert _parse_intent('"create_entry"') == "create_entry"
        assert _parse_intent("'update_entry'") == "update_entry"

    def test_invalid_intent_returns_unknown(self):
        assert _parse_intent("not_a_real_intent") == "unknown"
        assert _parse_intent("") == "unknown"
        assert _parse_intent("   ") == "unknown"

    def test_partial_match_returns_unknown(self):
        assert _parse_intent("create") == "unknown"
        assert _parse_intent("entry") == "unknown"

    def test_extra_text_returns_unknown(self):
        assert _parse_intent("The intent is create_entry") == "unknown"


class TestClassifyIntentNode:
    """Tests for classify_intent_node with mocked Groq."""

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_classifies_create_entry(self, mock_groq_cls, mock_settings):
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "create_entry"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="Log 2 hours for DEV-123 today")
        result = classify_intent_node(state)

        assert result["intent"] == "create_entry"
        assert "response" not in result  # No help message for valid intents

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_classifies_query_entries(self, mock_groq_cls, mock_settings):
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "query_entries"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="Show me my timesheets from last week")
        result = classify_intent_node(state)

        assert result["intent"] == "query_entries"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_classifies_update_entry(self, mock_groq_cls, mock_settings):
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "update_entry"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="Change my entry from yesterday to 3 hours")
        result = classify_intent_node(state)

        assert result["intent"] == "update_entry"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_classifies_summarise_day(self, mock_groq_cls, mock_settings):
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "summarise_day"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="What did I do today?")
        result = classify_intent_node(state)

        assert result["intent"] == "summarise_day"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_classifies_general_question(self, mock_groq_cls, mock_settings):
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "general_question"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="What is the timesheet submission deadline?")
        result = classify_intent_node(state)

        assert result["intent"] == "general_question"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_unknown_intent_returns_help_message(self, mock_groq_cls, mock_settings):
        """Requirement 6.3: Return help message for unrecognised intents."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "unknown"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="asdf random gibberish")
        result = classify_intent_node(state)

        assert result["intent"] == "unknown"
        assert result["response"] == HELP_MESSAGE

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_groq_error_returns_unknown_with_error(self, mock_groq_cls, mock_settings):
        """Requirement 14.1: Graceful degradation when Groq is unavailable."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_groq_cls.return_value.invoke.side_effect = Exception("Groq API timeout")

        state = _make_state(message="Log 2 hours for DEV-123")
        result = classify_intent_node(state)

        assert result["intent"] == "unknown"
        assert result["response"] == HELP_MESSAGE
        assert "error" in result
        assert "Intent classification unavailable" in result["error"]

    def test_empty_message_returns_unknown(self):
        """Empty messages should be handled without calling Groq."""
        state = _make_state(message="")
        result = classify_intent_node(state)

        assert result["intent"] == "unknown"
        assert result["response"] == HELP_MESSAGE

    def test_whitespace_only_message_returns_unknown(self):
        """Whitespace-only messages should be handled without calling Groq."""
        state = _make_state(message="   \n\t  ")
        result = classify_intent_node(state)

        assert result["intent"] == "unknown"
        assert result["response"] == HELP_MESSAGE

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_llm_returns_unexpected_text_mapped_to_unknown(
        self, mock_groq_cls, mock_settings
    ):
        """If LLM returns text that doesn't match a valid intent, map to unknown."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "I think the user wants to create an entry"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="Log time please")
        result = classify_intent_node(state)

        assert result["intent"] == "unknown"
        assert result["response"] == HELP_MESSAGE


class TestValidIntents:
    """Tests for the VALID_INTENTS constant."""

    def test_contains_all_required_intents(self):
        """Requirement 6.2: All specified intents must be supported."""
        required = {
            "create_entry",
            "query_entries",
            "update_entry",
            "summarise_day",
            "general_question",
        }
        assert VALID_INTENTS == required

    def test_unknown_is_not_in_valid_intents(self):
        """'unknown' is a fallback, not a classifiable intent."""
        assert "unknown" not in VALID_INTENTS
