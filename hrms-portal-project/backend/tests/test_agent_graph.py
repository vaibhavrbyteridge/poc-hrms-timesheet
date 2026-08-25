"""Unit tests for the LangGraph agent state and graph definition.

Tests verify:
- AgentState has all required fields
- Graph routing logic for unknown intents (skip to response)
- Graph routing logic for read operations (skip confirmation/persistence)
- Graph routing logic for write operations (go through confirmation)
- Conditional edge functions return correct targets
"""

import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, ".")

from app.agent.graph import (
    WRITE_INTENTS,
    agent_graph,
    build_agent_graph,
    route_after_classification,
    route_after_confirmation,
    route_after_reasoning,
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


class TestAgentState:
    """Tests for AgentState TypedDict definition."""

    def test_state_has_all_required_fields(self):
        expected_fields = {
            # Core fields
            "user_id",
            "message",
            "intent",
            "context",
            "conversation_history",
            "draft_entries",
            "confirmation_required",
            "user_confirmed",
            "response",
            "error",
            "tool_calls",
            "follow_up_count",
            "missing_params",
            # Autonomous pipeline fields
            "target_date",
            "collection_plan",
            "jira_activities",
            "calendar_activities",
            "teams_activities",
            "analyzed_activities",
            "total_meeting_hours",
            "total_dev_hours",
            "remaining_hours",
            "is_timesheet_complete",
            "approved_entries",
            "submission_result",
            "agent_errors",
            "adaptive_card_payload",
            "user_preferences",
            "follow_up_activities",
            # KPI data field
            "kpi_data",
        }
        assert set(AgentState.__annotations__.keys()) == expected_fields

    def test_state_field_count(self):
        assert len(AgentState.__annotations__) == 30


class TestRoutingFunctions:
    """Tests for conditional edge routing functions."""

    def test_route_after_classification_unknown_intent(self):
        state = _make_state(intent="unknown")
        assert route_after_classification(state) == "respond"

    def test_route_after_classification_known_intent(self):
        for intent in [
            "create_entry",
            "query_entries",
            "update_entry",
            "general_question",
        ]:
            state = _make_state(intent=intent)
            assert route_after_classification(state) == "retrieve_context"

    def test_route_after_classification_summarise_day(self):
        state = _make_state(intent="summarise_day")
        assert route_after_classification(state) == "autonomous_pipeline"

    def test_route_after_reasoning_write_operation(self):
        state = _make_state(confirmation_required=True)
        assert route_after_reasoning(state) == "confirm"

    def test_route_after_reasoning_read_operation(self):
        state = _make_state(confirmation_required=False)
        assert route_after_reasoning(state) == "respond"

    def test_route_after_confirmation_confirmed(self):
        state = _make_state(user_confirmed=True)
        assert route_after_confirmation(state) == "persist"

    def test_route_after_confirmation_rejected(self):
        state = _make_state(user_confirmed=False)
        assert route_after_confirmation(state) == "respond"

    def test_route_after_confirmation_not_yet_responded(self):
        state = _make_state(user_confirmed=None)
        assert route_after_confirmation(state) == "respond"


class TestWriteIntents:
    """Tests for write intent classification."""

    def test_create_entry_is_write_intent(self):
        assert "create_entry" in WRITE_INTENTS

    def test_update_entry_is_write_intent(self):
        assert "update_entry" in WRITE_INTENTS

    def test_query_entries_is_not_write_intent(self):
        assert "query_entries" not in WRITE_INTENTS

    def test_summarise_day_is_not_write_intent(self):
        assert "summarise_day" not in WRITE_INTENTS

    def test_general_question_is_not_write_intent(self):
        assert "general_question" not in WRITE_INTENTS


class TestGraphExecution:
    """Tests for end-to-end graph execution with stubs."""

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_unknown_intent_flow(self, mock_groq_cls, mock_settings):
        """Unknown intent should route directly to response generation."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "unknown"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="gibberish input")
        result = agent_graph.invoke(state)

        assert result["intent"] == "unknown"
        assert "not sure" in result["response"].lower()
        assert "creating timesheet entries" in result["response"].lower()

    def test_graph_compiles_successfully(self):
        """Graph should compile without errors."""
        graph = build_agent_graph()
        compiled = graph.compile()
        assert compiled is not None

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_graph_preserves_user_id(self, mock_groq_cls, mock_settings):
        """User ID should be preserved through the graph execution."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "unknown"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(user_id="user-abc-123")
        result = agent_graph.invoke(state)
        assert result["user_id"] == "user-abc-123"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_graph_preserves_message(self, mock_groq_cls, mock_settings):
        """Original message should be preserved through graph execution."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "unknown"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(message="What did I do today?")
        result = agent_graph.invoke(state)
        assert result["message"] == "What did I do today?"

    @patch("app.agent.nodes.intent_classifier.get_settings")
    @patch("app.agent.nodes.intent_classifier.ChatGroq")
    def test_error_state_produces_error_response(self, mock_groq_cls, mock_settings):
        """When error is set and intent is unknown, response should contain help or error info."""
        mock_settings.return_value.groq_api_key = "test-key"
        mock_response = MagicMock()
        mock_response.content = "unknown"
        mock_groq_cls.return_value.invoke.return_value = mock_response

        state = _make_state(error="Jira service unavailable")
        result = agent_graph.invoke(state)
        # The intent classifier sets HELP_MESSAGE for unknown intents, and
        # the response generator preserves it since a response is already set
        assert result["response"] != ""
        assert "not sure" in result["response"].lower() or "issue" in result["response"].lower()
