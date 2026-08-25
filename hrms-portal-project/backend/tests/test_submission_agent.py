"""Unit tests for the Submission Agent node.

Tests verify:
- Successful submission of all approved entries with original source preserved
- Confirmation message includes entry count and total hours
- Error handling for ToolExecutionError (retains entries, offers retry)
- Partial failure handling (some succeed, some fail)
- Empty approved_entries edge case

Requirements: 7.1, 7.2, 7.3, 7.4
"""

import sys
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, ".")

from app.agent.nodes.submission_agent import submission_agent_node
from app.agent.tools.update_timesheet import ToolExecutionError


def _make_state(**overrides) -> dict:
    """Create a minimal AgentState dict for testing."""
    base = {
        "user_id": "test-user-123",
        "message": "",
        "intent": "summarise_day",
        "context": {},
        "conversation_history": [],
        "draft_entries": [],
        "confirmation_required": False,
        "user_confirmed": True,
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
        "is_timesheet_complete": True,
        "approved_entries": [],
        "submission_result": None,
        "agent_errors": [],
        "adaptive_card_payload": None,
        "user_preferences": None,
        "follow_up_activities": [],
    }
    base.update(overrides)
    return base


def _make_entry(description="Task work", hours=2.0, jira_ref="PROJ-101", source="jira", **extra):
    """Create a sample approved entry dict."""
    entry = {
        "user_id": "test-user-123",
        "entry_date": "2024-06-15",
        "project_name": "Project Alpha",
        "description": description,
        "jira_ref": jira_ref,
        "hours": hours,
        "source": source,  # Preserved from original source (jira, calendar, etc.)
    }
    entry.update(extra)
    return entry


class TestSubmissionAgentSuccess:
    """Tests for successful submission scenarios."""

    @pytest.mark.asyncio
    async def test_submits_all_entries_successfully(self):
        """Requirement 7.1: Persist all entries to HRMS database."""
        entries = [
            _make_entry("Design API", 2.0, "PROJ-101"),
            _make_entry("Sprint meeting", 1.5, None),
        ]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                return_value={"id": "entry-001", "status": "draft"}
            )
            result = await submission_agent_node(state)

        assert result["submission_result"]["status"] == "success"
        assert result["submission_result"]["entries_submitted"] == 2
        assert result["submission_result"]["total_hours"] == 3.5
        assert result["approved_entries"] == []

    @pytest.mark.asyncio
    async def test_preserves_original_source(self):
        """Requirement 7.2: Source field preserves original source (jira, calendar, etc.)."""
        entries = [_make_entry("Work", 3.0, "PROJ-200", source="jira")]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                return_value={"id": "entry-001", "status": "draft"}
            )
            await submission_agent_node(state)

            # Check the entry passed to update_timesheet preserves the original source
            call_args = mock_tool.ainvoke.call_args[0][0]
            assert call_args["entry"]["source"] == "jira"

    @pytest.mark.asyncio
    async def test_confirmation_message_includes_count_and_hours(self):
        """Requirement 7.3: Confirmation states entry count and total hours."""
        entries = [
            _make_entry("Task A", 3.0),
            _make_entry("Task B", 2.5),
            _make_entry("Task C", 2.5),
        ]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                return_value={"id": "entry-001", "status": "draft"}
            )
            result = await submission_agent_node(state)

        assert "3" in result["response"]
        assert "8.0" in result["response"]

    @pytest.mark.asyncio
    async def test_single_entry_uses_singular_form(self):
        """Single entry confirmation uses 'entry' not 'entries'."""
        entries = [_make_entry("Solo task", 4.0)]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                return_value={"id": "entry-001", "status": "draft"}
            )
            result = await submission_agent_node(state)

        assert "1 timesheet entry" in result["response"]


class TestSubmissionAgentFailure:
    """Tests for failure scenarios."""

    @pytest.mark.asyncio
    async def test_all_entries_fail_retains_entries(self):
        """Requirement 7.4: On failure, retain entries and offer retry."""
        entries = [_make_entry("Task A", 3.0)]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=ToolExecutionError(
                    tool_name="update_timesheet",
                    reason="Database connection timeout",
                )
            )
            result = await submission_agent_node(state)

        assert result["submission_result"]["status"] == "failed"
        assert len(result["approved_entries"]) == 1  # Retained for retry
        assert "try again" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_failure_appends_to_agent_errors(self):
        """Errors are appended to agent_errors list."""
        entries = [_make_entry("Task A", 3.0)]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=ToolExecutionError(
                    tool_name="update_timesheet",
                    reason="Service unavailable",
                )
            )
            result = await submission_agent_node(state)

        assert len(result["agent_errors"]) == 1
        assert result["agent_errors"][0]["source"] == "submission_agent"

    @pytest.mark.asyncio
    async def test_failure_preserves_existing_errors(self):
        """New errors append to existing agent_errors."""
        existing_error = {
            "source": "jira_agent",
            "error": "Jira unavailable",
            "timestamp": "2024-06-15T08:00:00",
        }
        entries = [_make_entry("Task A", 3.0)]
        state = _make_state(approved_entries=entries, agent_errors=[existing_error])

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=RuntimeError("Connection refused")
            )
            result = await submission_agent_node(state)

        assert len(result["agent_errors"]) == 2
        assert result["agent_errors"][0]["source"] == "jira_agent"
        assert result["agent_errors"][1]["source"] == "submission_agent"

    @pytest.mark.asyncio
    async def test_unexpected_exception_handled_gracefully(self):
        """Unexpected exceptions are caught and reported."""
        entries = [_make_entry("Task A", 3.0)]
        state = _make_state(approved_entries=entries)

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(
                side_effect=RuntimeError("Unexpected DB error")
            )
            result = await submission_agent_node(state)

        assert result["submission_result"]["status"] == "failed"
        assert "Unexpected DB error" in result["response"]


class TestSubmissionAgentPartialFailure:
    """Tests for partial failure scenarios."""

    @pytest.mark.asyncio
    async def test_partial_failure_reports_both_counts(self):
        """Partial failure reports succeeded and failed counts."""
        entries = [
            _make_entry("Task A", 3.0),
            _make_entry("Task B", 2.0),
            _make_entry("Task C", 3.0),
        ]
        state = _make_state(approved_entries=entries)

        call_count = 0

        async def side_effect(args):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise ToolExecutionError(
                    tool_name="update_timesheet",
                    reason="Timeout",
                )
            return {"id": f"entry-{call_count:03d}", "status": "draft"}

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=side_effect)
            result = await submission_agent_node(state)

        assert result["submission_result"]["status"] == "partial"
        assert result["submission_result"]["entries_submitted"] == 2
        assert result["submission_result"]["entries_failed"] == 1
        # Only failed entries retained for retry
        assert len(result["approved_entries"]) == 1

    @pytest.mark.asyncio
    async def test_partial_failure_offers_retry(self):
        """Partial failure message offers to retry failed entries."""
        entries = [
            _make_entry("Task A", 3.0),
            _make_entry("Task B", 2.0),
        ]
        state = _make_state(approved_entries=entries)

        call_count = 0

        async def side_effect(args):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise ToolExecutionError(
                    tool_name="update_timesheet",
                    reason="Network error",
                )
            return {"id": f"entry-{call_count:03d}", "status": "draft"}

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock(side_effect=side_effect)
            result = await submission_agent_node(state)

        assert "retry" in result["response"].lower()


class TestSubmissionAgentEdgeCases:
    """Tests for edge cases."""

    @pytest.mark.asyncio
    async def test_empty_approved_entries(self):
        """No entries returns appropriate message without calling tool."""
        state = _make_state(approved_entries=[])

        with patch(
            "app.agent.nodes.submission_agent.update_timesheet"
        ) as mock_tool:
            mock_tool.ainvoke = AsyncMock()
            result = await submission_agent_node(state)

        mock_tool.ainvoke.assert_not_called()
        assert result["submission_result"]["status"] == "no_entries"
        assert "no approved entries" in result["response"].lower()
