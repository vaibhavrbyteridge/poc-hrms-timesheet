"""Unit tests for the Compliance Agent node.

Tests verify:
- Gap calculation: remaining_hours = required_daily_hours - (meeting + dev)
- Timesheet completeness flag when gap <= 0
- Gap message with specific numeric values when remaining > 0
- Completeness message without follow-up questions when complete
- No generic "How many hours" questions in any response

Requirements: 4.1, 4.2, 4.3, 10.1, 10.2, 10.3
"""

import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, ".")

from app.agent.nodes.compliance_agent import compliance_agent_node
from app.agent.services.config_service import AgentConfigService


def _make_state(**overrides) -> dict:
    """Create a minimal AgentState dict for testing."""
    base = {
        "user_id": "test-user-123",
        "message": "What did I do today?",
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
        "target_date": "2024-06-15",
        "collection_plan": None,
        "jira_activities": [],
        "calendar_activities": [],
        "teams_activities": [],
        "analyzed_activities": [],
        "total_meeting_hours": 0.0,
        "total_dev_hours": 0.0,
        "remaining_hours": 0.0,
        "is_timesheet_complete": False,
        "approved_entries": [],
        "submission_result": None,
        "agent_errors": [],
        "adaptive_card_payload": None,
        "user_preferences": None,
        "follow_up_activities": [],
    }
    base.update(overrides)
    return base


def _make_config_service(required_daily_hours: float = 8.0) -> AgentConfigService:
    """Create a mock config service with specified daily hours."""
    service = MagicMock(spec=AgentConfigService)
    service.get_required_daily_hours.return_value = required_daily_hours
    return service


class TestGapCalculation:
    """Tests for gap calculation logic (Requirement 4.1)."""

    @pytest.mark.asyncio
    async def test_calculates_remaining_hours_correctly(self):
        """Req 4.1: remaining = required - (meetings + dev)."""
        state = _make_state(total_meeting_hours=3.0, total_dev_hours=2.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        assert result["remaining_hours"] == 3.0

    @pytest.mark.asyncio
    async def test_zero_activities_full_gap(self):
        """When no hours identified, remaining equals full daily target."""
        state = _make_state(total_meeting_hours=0.0, total_dev_hours=0.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        assert result["remaining_hours"] == 8.0
        assert result["is_timesheet_complete"] is False

    @pytest.mark.asyncio
    async def test_exact_match_is_complete(self):
        """Req 4.3: remaining <= 0 means complete."""
        state = _make_state(total_meeting_hours=4.0, total_dev_hours=4.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        assert result["remaining_hours"] == 0.0
        assert result["is_timesheet_complete"] is True

    @pytest.mark.asyncio
    async def test_exceeding_target_is_complete(self):
        """Req 4.3: exceeding daily target still marks complete."""
        state = _make_state(total_meeting_hours=5.0, total_dev_hours=4.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        assert result["remaining_hours"] == -1.0
        assert result["is_timesheet_complete"] is True

    @pytest.mark.asyncio
    async def test_custom_daily_hours(self):
        """Gap calculation works with non-default daily hours."""
        state = _make_state(total_meeting_hours=2.0, total_dev_hours=1.0)
        config = _make_config_service(6.0)

        result = await compliance_agent_node(state, config_service=config)

        assert result["remaining_hours"] == 3.0
        assert result["is_timesheet_complete"] is False


class TestGapMessage:
    """Tests for gap message generation (Requirements 4.2, 10.1, 10.3)."""

    @pytest.mark.asyncio
    async def test_gap_message_contains_specific_values(self):
        """Req 4.2, 10.3: Message includes total hours and remaining hours."""
        state = _make_state(total_meeting_hours=4.5, total_dev_hours=2.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"]
        assert "6.5" in response  # total identified hours
        assert "1.5" in response  # remaining hours
        assert "4.5" in response  # meeting hours
        assert "2.0" in response  # dev hours

    @pytest.mark.asyncio
    async def test_gap_message_asks_what_user_worked_on(self):
        """Req 10.3: Concludes with specific question about unaccounted time."""
        state = _make_state(total_meeting_hours=3.0, total_dev_hours=2.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"]
        assert "What did you work on during that time?" in response

    @pytest.mark.asyncio
    async def test_gap_message_does_not_ask_generic_questions(self):
        """Req 10.1: Must NOT ask 'How many hours did you work?'."""
        state = _make_state(total_meeting_hours=3.0, total_dev_hours=2.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"].lower()
        assert "how many hours did you work" not in response
        assert "how many hours" not in response
        assert "what are your hours" not in response


class TestCompletenessMessage:
    """Tests for completeness message (Requirements 4.3, 10.2)."""

    @pytest.mark.asyncio
    async def test_complete_message_does_not_ask_questions(self):
        """Req 4.3: No follow-up questions when complete."""
        state = _make_state(total_meeting_hours=5.0, total_dev_hours=4.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"]
        assert "?" not in response
        assert "What did you work on" not in response

    @pytest.mark.asyncio
    async def test_complete_message_contains_totals(self):
        """Complete message includes total identified hours."""
        state = _make_state(total_meeting_hours=4.0, total_dev_hours=4.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"]
        assert "8.0" in response  # total identified
        assert "complete" in response.lower()

    @pytest.mark.asyncio
    async def test_complete_message_includes_breakdown(self):
        """Complete message shows meeting and dev hours breakdown."""
        state = _make_state(total_meeting_hours=3.0, total_dev_hours=5.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        response = result["response"]
        assert "3.0" in response  # meeting hours
        assert "5.0" in response  # dev hours


class TestReturnStructure:
    """Tests for the returned state update dict structure."""

    @pytest.mark.asyncio
    async def test_returns_all_required_fields(self):
        """Node returns remaining_hours, is_timesheet_complete, and response."""
        state = _make_state(total_meeting_hours=2.0, total_dev_hours=3.0)
        config = _make_config_service(8.0)

        result = await compliance_agent_node(state, config_service=config)

        assert "remaining_hours" in result
        assert "is_timesheet_complete" in result
        assert "response" in result

    @pytest.mark.asyncio
    async def test_uses_default_config_when_none_provided(self):
        """Node creates a default AgentConfigService if none is given."""
        state = _make_state(total_meeting_hours=4.0, total_dev_hours=4.0)

        # Should not raise — will use default config service internally
        result = await compliance_agent_node(state)

        assert "remaining_hours" in result
        assert "is_timesheet_complete" in result
        assert "response" in result
