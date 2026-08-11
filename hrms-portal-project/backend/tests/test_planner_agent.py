"""Unit tests for the Planner Agent node.

Tests verify:
- Date parsing from user messages (today, yesterday, ISO, named dates)
- Default to today when no date is specified
- Collection plan structure
- Async node returns correct state updates

Requirements: 1.1, 1.5
"""

import sys
from datetime import date, timedelta
from unittest.mock import patch

import pytest

sys.path.insert(0, ".")

from app.agent.nodes.planner_agent import (
    _build_collection_plan,
    _parse_target_date,
    planner_agent_node,
)


class TestParseTargetDate:
    """Tests for the _parse_target_date helper function."""

    def test_today_keyword(self):
        result = _parse_target_date("What did I do today?")
        assert result == date.today()

    def test_yesterday_keyword(self):
        result = _parse_target_date("Summarise yesterday")
        assert result == date.today() - timedelta(days=1)

    def test_yesterday_in_sentence(self):
        result = _parse_target_date("What did I work on yesterday?")
        assert result == date.today() - timedelta(days=1)

    def test_day_before_yesterday(self):
        result = _parse_target_date("Show me day before yesterday")
        assert result == date.today() - timedelta(days=2)

    def test_iso_date_format(self):
        result = _parse_target_date("Show my timesheet for 2024-01-15")
        assert result == date(2024, 1, 15)

    def test_iso_date_in_sentence(self):
        result = _parse_target_date("What did I do on 2024-03-20?")
        assert result == date(2024, 3, 20)

    def test_named_date_month_first(self):
        """January 15 format."""
        result = _parse_target_date("Show me January 15")
        # Should resolve to Jan 15 of current or previous year
        today = date.today()
        expected = date(today.year, 1, 15)
        if (expected - today).days > 30:
            expected = date(today.year - 1, 1, 15)
        assert result == expected

    def test_named_date_day_first(self):
        """15th January format."""
        result = _parse_target_date("Show me 15th January")
        today = date.today()
        expected = date(today.year, 1, 15)
        if (expected - today).days > 30:
            expected = date(today.year - 1, 1, 15)
        assert result == expected

    def test_abbreviated_month_name(self):
        """Jan 15 format."""
        result = _parse_target_date("What about Jan 15")
        today = date.today()
        expected = date(today.year, 1, 15)
        if (expected - today).days > 30:
            expected = date(today.year - 1, 1, 15)
        assert result == expected

    def test_day_with_ordinal_suffix(self):
        """15th Jan, 1st Feb, 2nd Mar, 3rd Apr."""
        result = _parse_target_date("Show me 1st Feb")
        today = date.today()
        expected = date(today.year, 2, 1)
        if (expected - today).days > 30:
            expected = date(today.year - 1, 2, 1)
        assert result == expected

    def test_defaults_to_today_with_no_date(self):
        """When no date is found, default to today."""
        result = _parse_target_date("What did I work on?")
        assert result == date.today()

    def test_defaults_to_today_with_empty_message(self):
        result = _parse_target_date("")
        assert result == date.today()

    def test_defaults_to_today_with_unrelated_numbers(self):
        """Numbers that don't form a valid date should not confuse the parser."""
        result = _parse_target_date("I logged 3 hours on DEV-456")
        assert result == date.today()

    def test_case_insensitive_keywords(self):
        result = _parse_target_date("YESTERDAY I was busy")
        assert result == date.today() - timedelta(days=1)

    def test_case_insensitive_today(self):
        result = _parse_target_date("TODAY please")
        assert result == date.today()


class TestBuildCollectionPlan:
    """Tests for the _build_collection_plan helper function."""

    def test_includes_all_sources(self):
        plan = _build_collection_plan()
        assert "jira" in plan["sources"]
        assert "calendar" in plan["sources"]
        assert "teams" in plan["sources"]

    def test_parallel_flag_is_true(self):
        plan = _build_collection_plan()
        assert plan["parallel"] is True

    def test_plan_has_expected_keys(self):
        plan = _build_collection_plan()
        assert "sources" in plan
        assert "parallel" in plan


class TestPlannerAgentNode:
    """Tests for the planner_agent_node async function."""

    @pytest.mark.asyncio
    async def test_returns_target_date_iso_string(self):
        state = {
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        assert "target_date" in result
        assert result["target_date"] == date.today().isoformat()

    @pytest.mark.asyncio
    async def test_returns_collection_plan(self):
        state = {
            "user_id": "test-user-123",
            "message": "Summarise my day",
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        assert "collection_plan" in result
        assert result["collection_plan"]["sources"] == ["jira", "calendar", "teams"]
        assert result["collection_plan"]["parallel"] is True

    @pytest.mark.asyncio
    async def test_parses_yesterday_from_message(self):
        state = {
            "user_id": "test-user-123",
            "message": "What did I do yesterday?",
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        expected_date = (date.today() - timedelta(days=1)).isoformat()
        assert result["target_date"] == expected_date

    @pytest.mark.asyncio
    async def test_parses_iso_date_from_message(self):
        state = {
            "user_id": "test-user-123",
            "message": "Show my timesheet for 2024-06-15",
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        assert result["target_date"] == "2024-06-15"

    @pytest.mark.asyncio
    async def test_defaults_to_today_with_no_date_in_message(self):
        """Requirement 1.1: No clarifying questions - default to today."""
        state = {
            "user_id": "test-user-123",
            "message": "What's my schedule?",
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        assert result["target_date"] == date.today().isoformat()

    @pytest.mark.asyncio
    async def test_does_not_ask_clarifying_questions(self):
        """Requirement 1.1: No clarifying questions or response set."""
        state = {
            "user_id": "test-user-123",
            "message": "Summarise my day",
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
            "target_date": None,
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

        result = await planner_agent_node(state)

        # Planner should NOT set a response or ask questions
        assert "response" not in result
        assert "missing_params" not in result
