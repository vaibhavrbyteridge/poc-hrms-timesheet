"""Unit tests for the Jira Agent node.

Tests verify:
- Successful Jira ticket retrieval and transformation to JiraActivity
- Error handling for ToolExecutionError (appends to agent_errors, returns empty list)
- Error handling for unexpected exceptions
- Correct invocation of get_jira_tickets with days=1

Requirements: 1.2, 1.6, 9.5
"""

import sys
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, ".")

from app.agent.nodes.jira_agent import _transform_ticket, jira_agent_node
from app.agent.tools.get_jira_tickets import ToolExecutionError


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


class TestTransformTicket:
    """Tests for the _transform_ticket helper function."""

    def test_transforms_complete_ticket(self):
        ticket = {
            "ticket_id": "PROJ-123",
            "summary": "Implement login feature",
            "story_points": 3.0,
            "status": "In Progress",
            "sprint_name": "Sprint 5",
            "updated_at": "2024-06-15T10:30:00",
        }
        result = _transform_ticket(ticket, "2024-06-15")

        assert result["ticket_id"] == "PROJ-123"
        assert result["summary"] == "Implement login feature"
        assert result["story_points"] == 3.0
        assert result["status"] == "In Progress"
        assert result["updated_at"] == "2024-06-15T10:30:00"

    def test_transforms_ticket_without_story_points(self):
        ticket = {
            "ticket_id": "PROJ-456",
            "summary": "Bug fix",
            "story_points": None,
            "status": "Done",
            "sprint_name": "Sprint 5",
        }
        result = _transform_ticket(ticket, "2024-06-15")

        assert result["ticket_id"] == "PROJ-456"
        assert result["story_points"] is None

    def test_uses_target_date_fallback_for_updated_at(self):
        ticket = {
            "ticket_id": "PROJ-789",
            "summary": "Review PR",
            "story_points": 1.0,
            "status": "In Progress",
            "sprint_name": "Sprint 5",
        }
        result = _transform_ticket(ticket, "2024-06-15")

        assert result["updated_at"] == "2024-06-15T00:00:00"

    def test_handles_missing_fields_gracefully(self):
        ticket = {}
        result = _transform_ticket(ticket, "2024-06-15")

        assert result["ticket_id"] == ""
        assert result["summary"] == ""
        assert result["story_points"] is None
        assert result["status"] == ""
        assert result["updated_at"] == "2024-06-15T00:00:00"


class TestJiraAgentNode:
    """Tests for the jira_agent_node async function."""

    @pytest.mark.asyncio
    async def test_success_returns_jira_activities(self):
        """Requirement 1.2: Retrieve Jira tickets for the user."""
        raw_tickets = [
            {
                "ticket_id": "PROJ-101",
                "summary": "Design API",
                "story_points": 2.0,
                "status": "In Progress",
                "sprint_name": "Sprint 5",
                "updated_at": "2024-06-15T09:00:00",
            },
            {
                "ticket_id": "PROJ-102",
                "summary": "Write tests",
                "story_points": 1.0,
                "status": "Done",
                "sprint_name": "Sprint 5",
                "updated_at": "2024-06-15T14:00:00",
            },
        ]
        state = _make_state()

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value=raw_tickets)
            result = await jira_agent_node(state)

        assert len(result["jira_activities"]) == 2
        assert result["jira_activities"][0]["ticket_id"] == "PROJ-101"
        assert result["jira_activities"][1]["ticket_id"] == "PROJ-102"
        assert "agent_errors" not in result

    @pytest.mark.asyncio
    async def test_calls_tool_with_days_one(self):
        """Verify the tool is called with days=1 for single day retrieval."""
        state = _make_state(user_id="user-abc")

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value=[])
            await jira_agent_node(state)

            mock_tool.ainvoke.assert_called_once_with(
                {"user_id": "user-abc", "days": 1}
            )

    @pytest.mark.asyncio
    async def test_empty_results_returns_empty_list(self):
        state = _make_state()

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(return_value=[])
            result = await jira_agent_node(state)

        assert result["jira_activities"] == []
        assert "agent_errors" not in result

    @pytest.mark.asyncio
    async def test_tool_execution_error_appends_to_agent_errors(self):
        """Requirement 1.6, 9.5: On failure, append error and return empty list."""
        state = _make_state()

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=ToolExecutionError(
                    tool_name="get_jira_tickets",
                    reason="Jira API returned 503",
                    alternatives=["get_calendar_events"],
                )
            )
            result = await jira_agent_node(state)

        assert result["jira_activities"] == []
        assert len(result["agent_errors"]) == 1
        assert result["agent_errors"][0]["source"] == "jira_agent"
        assert "Jira API returned 503" in result["agent_errors"][0]["error"]
        assert "timestamp" in result["agent_errors"][0]

    @pytest.mark.asyncio
    async def test_unexpected_exception_appends_to_agent_errors(self):
        """Requirement 9.5: Unexpected errors are handled gracefully."""
        state = _make_state()

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=RuntimeError("Connection refused")
            )
            result = await jira_agent_node(state)

        assert result["jira_activities"] == []
        assert len(result["agent_errors"]) == 1
        assert result["agent_errors"][0]["source"] == "jira_agent"
        assert "Connection refused" in result["agent_errors"][0]["error"]

    @pytest.mark.asyncio
    async def test_preserves_existing_agent_errors(self):
        """Errors should be appended, not overwrite existing errors."""
        existing_error = {
            "source": "calendar_agent",
            "error": "Calendar unavailable",
            "timestamp": "2024-06-15T08:00:00",
        }
        state = _make_state(agent_errors=[existing_error])

        with patch(
            "app.agent.nodes.jira_agent.get_jira_tickets"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=ToolExecutionError(
                    tool_name="get_jira_tickets",
                    reason="Timeout",
                )
            )
            result = await jira_agent_node(state)

        assert len(result["agent_errors"]) == 2
        assert result["agent_errors"][0]["source"] == "calendar_agent"
        assert result["agent_errors"][1]["source"] == "jira_agent"
