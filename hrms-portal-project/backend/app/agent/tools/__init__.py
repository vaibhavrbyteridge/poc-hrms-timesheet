"""Tool definitions for the AI agent's tool-mediated access pattern.

All external data access by the AI agent goes through these tool functions.
The LLM (Groq) never directly accesses external systems — it is a reasoning
engine only, and all data retrieval/persistence is tool-mediated.

Requirements:
- 14.1: Groq is reasoning engine only, never directly connects to external systems
- 14.2: External data access goes through defined tool functions only
- 14.3: If response references external data without a tool call, discard and re-prompt
- 14.5: Tool invocations timeout after 30 seconds
- 14.6: If a tool fails, inform user which tool failed and suggest alternatives

Available tools:
- get_calendar_events: Retrieve calendar events from Microsoft Graph
- get_jira_tickets: Retrieve assigned Jira tickets
- retrieve_timesheet: Retrieve existing timesheet entries
- retrieve_chat_history: Retrieve conversation history for context
- retrieve_kpi_data: Retrieve KPI/KRA progress for the current quarter
- update_timesheet: Create or update a timesheet entry (requires confirmation)
- store_audit_log: Store an audit log entry for compliance
"""

from app.agent.tools.get_calendar_events import get_calendar_events
from app.agent.tools.get_jira_tickets import get_jira_tickets
from app.agent.tools.retrieve_chat_history import retrieve_chat_history
from app.agent.tools.retrieve_kpi_data import retrieve_kpi_data
from app.agent.tools.retrieve_timesheet import retrieve_timesheet
from app.agent.tools.store_audit_log import store_audit_log
from app.agent.tools.update_timesheet import update_timesheet

__all__ = [
    "get_calendar_events",
    "get_jira_tickets",
    "retrieve_chat_history",
    "retrieve_kpi_data",
    "retrieve_timesheet",
    "store_audit_log",
    "update_timesheet",
]
