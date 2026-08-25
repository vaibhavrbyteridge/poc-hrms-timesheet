"""Context retrieval node for the LangGraph AI timesheet assistant.

This node is called after intent classification. It examines the classified
intent and gathers relevant data from external tools/services. The node
handles tool failures gracefully by logging warnings and continuing with
whatever data is available.

Intent-to-tool mapping:
- create_entry → retrieve_chat_history, get_jira_tickets
- query_entries → retrieve_timesheet
- update_entry → retrieve_timesheet, retrieve_chat_history
- summarise_day → get_calendar_events, get_jira_tickets, retrieve_timesheet, retrieve_kpi_data
- general_question → retrieve_chat_history

Requirements:
- 6.7: Retrieve up to last 20 messages for context
- 14.2: When external data is needed, invoke defined tool functions
"""

import logging
from datetime import date, timedelta

from app.agent.state import AgentState
from app.agent.tools import (
    get_calendar_events,
    get_jira_tickets,
    retrieve_chat_history,
    retrieve_kpi_data,
    retrieve_timesheet,
)

logger = logging.getLogger("app.agent.nodes.context_retriever")


async def retrieve_context_node(state: AgentState) -> dict:
    """Retrieve relevant external data based on the classified intent.

    Examines state['intent'] and calls the appropriate tool functions to
    gather context. Records each tool invocation in the tool_calls list.
    Handles failures gracefully by logging a warning and continuing.

    Args:
        state: The current AgentState with classified intent and user_id.

    Returns:
        Partial state update with 'context', 'conversation_history', and 'tool_calls'.
    """
    intent = state.get("intent")
    user_id = state.get("user_id", "")
    tool_calls: list[dict] = list(state.get("tool_calls", []))
    context: dict = {}
    conversation_history: list[dict] = []

    today = date.today()
    today_str = today.isoformat()

    logger.info("Retrieving context for intent=%s, user=%s", intent, user_id)

    if intent == "create_entry":
        conversation_history = await _call_retrieve_chat_history(
            user_id, tool_calls
        )
        context["jira_tickets"] = await _call_get_jira_tickets(
            user_id, tool_calls
        )
        # Also fetch calendar events to handle cases where user wants to log
        # activities mentioned in conversation (e.g., "log the meetings I mentioned")
        context["calendar_events"] = await _call_get_calendar_events(
            user_id, today_str, today_str, tool_calls
        )
        # Fetch existing timesheet entries to avoid duplicates
        context["timesheet_entries"] = await _call_retrieve_timesheet(
            user_id, today_str, today_str, tool_calls
        )

    elif intent == "query_entries":
        # Default to last 30 days for querying
        start_date = (today - timedelta(days=30)).isoformat()
        context["timesheet_entries"] = await _call_retrieve_timesheet(
            user_id, start_date, today_str, tool_calls
        )

    elif intent == "update_entry":
        start_date = (today - timedelta(days=30)).isoformat()
        context["timesheet_entries"] = await _call_retrieve_timesheet(
            user_id, start_date, today_str, tool_calls
        )
        conversation_history = await _call_retrieve_chat_history(
            user_id, tool_calls
        )

    elif intent == "summarise_day":
        context["calendar_events"] = await _call_get_calendar_events(
            user_id, today_str, today_str, tool_calls
        )
        context["jira_tickets"] = await _call_get_jira_tickets(
            user_id, tool_calls
        )
        context["timesheet_entries"] = await _call_retrieve_timesheet(
            user_id, today_str, today_str, tool_calls
        )
        # Include KPI progress for daily reminders
        context["kpi_data"] = await _call_retrieve_kpi_data(
            user_id, tool_calls
        )

    elif intent == "general_question":
        conversation_history = await _call_retrieve_chat_history(
            user_id, tool_calls
        )

    else:
        # Unknown or None intent — retrieve conversation history as baseline
        conversation_history = await _call_retrieve_chat_history(
            user_id, tool_calls
        )

    return {
        "context": context,
        "conversation_history": conversation_history,
        "tool_calls": tool_calls,
    }


# --- Private helper functions for tool invocations ---


async def _call_retrieve_chat_history(
    user_id: str, tool_calls: list[dict]
) -> list[dict]:
    """Call retrieve_chat_history tool with error handling.

    Retrieves up to 20 messages per Requirement 6.7.
    """
    tool_record = {
        "tool": "retrieve_chat_history",
        "args": {"user_id": user_id, "limit": 20},
        "status": "pending",
    }
    try:
        result = await retrieve_chat_history.ainvoke({"user_id": user_id, "limit": 20})
        tool_record["status"] = "success"
        tool_record["result_count"] = len(result) if isinstance(result, list) else 0
        tool_calls.append(tool_record)
        return result if isinstance(result, list) else []
    except Exception as e:
        logger.warning(
            "Failed to retrieve chat history for user=%s: %s", user_id, str(e)
        )
        tool_record["status"] = "failed"
        tool_record["error"] = str(e)
        tool_calls.append(tool_record)
        return []


async def _call_get_calendar_events(
    user_id: str, start_date: str, end_date: str, tool_calls: list[dict]
) -> list[dict]:
    """Call get_calendar_events tool with error handling."""
    tool_record = {
        "tool": "get_calendar_events",
        "args": {
            "user_id": user_id,
            "start_date": start_date,
            "end_date": end_date,
        },
        "status": "pending",
    }
    try:
        result = await get_calendar_events.ainvoke(
            {"user_id": user_id, "start_date": start_date, "end_date": end_date}
        )
        tool_record["status"] = "success"
        tool_record["result_count"] = len(result) if isinstance(result, list) else 0
        tool_calls.append(tool_record)
        return result if isinstance(result, list) else []
    except Exception as e:
        logger.warning(
            "Failed to retrieve calendar events for user=%s: %s",
            user_id,
            str(e),
        )
        tool_record["status"] = "failed"
        tool_record["error"] = str(e)
        tool_calls.append(tool_record)
        return []


async def _call_get_jira_tickets(
    user_id: str, tool_calls: list[dict]
) -> list[dict]:
    """Call get_jira_tickets tool with error handling."""
    tool_record = {
        "tool": "get_jira_tickets",
        "args": {"user_id": user_id, "days": 14},
        "status": "pending",
    }
    try:
        result = await get_jira_tickets.ainvoke({"user_id": user_id, "days": 14})
        tool_record["status"] = "success"
        tool_record["result_count"] = len(result) if isinstance(result, list) else 0
        tool_calls.append(tool_record)
        return result if isinstance(result, list) else []
    except Exception as e:
        logger.warning(
            "Failed to retrieve Jira tickets for user=%s: %s",
            user_id,
            str(e),
        )
        tool_record["status"] = "failed"
        tool_record["error"] = str(e)
        tool_calls.append(tool_record)
        return []


async def _call_retrieve_timesheet(
    user_id: str, start_date: str, end_date: str, tool_calls: list[dict]
) -> list[dict]:
    """Call retrieve_timesheet tool with error handling."""
    tool_record = {
        "tool": "retrieve_timesheet",
        "args": {
            "user_id": user_id,
            "start_date": start_date,
            "end_date": end_date,
        },
        "status": "pending",
    }
    try:
        result = await retrieve_timesheet.ainvoke(
            {"user_id": user_id, "start_date": start_date, "end_date": end_date}
        )
        tool_record["status"] = "success"
        tool_record["result_count"] = len(result) if isinstance(result, list) else 0
        tool_calls.append(tool_record)
        return result if isinstance(result, list) else []
    except Exception as e:
        logger.warning(
            "Failed to retrieve timesheet entries for user=%s: %s",
            user_id,
            str(e),
        )
        tool_record["status"] = "failed"
        tool_record["error"] = str(e)
        tool_calls.append(tool_record)
        return []


async def _call_retrieve_kpi_data(
    user_id: str, tool_calls: list[dict]
) -> dict:
    """Call retrieve_kpi_data tool with error handling."""
    tool_record = {
        "tool": "retrieve_kpi_data",
        "args": {"user_id": user_id},
        "status": "pending",
    }
    try:
        result = await retrieve_kpi_data(user_id)
        tool_record["status"] = "success"
        tool_record["has_data"] = result.get("has_active_quarter", False)
        tool_calls.append(tool_record)
        return result if isinstance(result, dict) else {}
    except Exception as e:
        logger.warning(
            "Failed to retrieve KPI data for user=%s: %s",
            user_id,
            str(e),
        )
        tool_record["status"] = "failed"
        tool_record["error"] = str(e)
        tool_calls.append(tool_record)
        return {}
