"""Intent classification node using Groq as the reasoning engine.

Classifies user messages into one of the supported intent categories:
- create_entry: User wants to create a new timesheet entry
- query_entries: User wants to view/search timesheet entries
- update_entry: User wants to modify an existing entry
- summarise_day: User wants a summary of their daily activities
- general_question: User has a general question about timesheets
- unknown: Intent could not be classified

Requirements: 6.2, 6.3, 14.1
"""

import logging
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.agent.state import AgentState
from app.config import get_settings

logger = logging.getLogger(__name__)

# Valid intent categories per Requirement 6.2
VALID_INTENTS: set[str] = {
    "create_entry",
    "query_entries",
    "update_entry",
    "summarise_day",
    "general_question",
}

IntentType = Literal[
    "create_entry",
    "query_entries",
    "update_entry",
    "summarise_day",
    "general_question",
    "unknown",
]

CLASSIFICATION_SYSTEM_PROMPT = """You are an intent classifier for a timesheet management assistant.
Classify the user's message into exactly one of these intents:

- create_entry: User wants to log, add, or create a new timesheet entry with SPECIFIC details they are providing (e.g. "Log 2 hours for SCRUM-123", "Add entry for bug fixing")
- query_entries: User wants to view, list, search, or filter their past timesheet entries
- update_entry: User wants to edit, modify, or change an existing timesheet entry
- summarise_day: User wants to know what they worked on today, what tasks they have, their schedule, KPIs, KRAs, performance goals, or wants suggestions for timesheet entries. ALSO use this intent when user wants to LOG/SUBMIT activities that were previously shown to them (e.g. "log it to my timesheet", "log them", "submit these", "create entries for these", "log the tasks I completed", "add these to timesheet"). This includes phrases like "I have completed working on X, Y, Z" followed by wanting to log.
- general_question: User is greeting, asking about timesheets in general, or asking how the system works (e.g. "hi", "hello", "how does this work?")

IMPORTANT: When user says "log it", "log them", "log these", "submit", "create entry" without specifying detailed parameters, and they're referring to previously discussed activities, classify as summarise_day (not create_entry).

Respond with ONLY the intent name. No explanation. No punctuation.
If truly ambiguous, choose general_question over unknown.
"""

HELP_MESSAGE = (
    "I'm not sure what you're asking. I can help you with:\n"
    "- Creating timesheet entries\n"
    "- Querying your timesheet history\n"
    "- Updating existing entries\n"
    "- Summarising your day's activities\n"
    "- Checking your KPI and KRA progress\n"
    "- Answering general questions about timesheets"
)


def _parse_intent(response_text: str) -> IntentType:
    """Parse the LLM response into a valid intent category.

    Performs case-insensitive matching and strips whitespace.
    Returns 'unknown' if the response doesn't match any valid intent.
    """
    cleaned = response_text.strip().lower().replace('"', "").replace("'", "")
    if cleaned in VALID_INTENTS:
        return cleaned  # type: ignore[return-value]
    return "unknown"


def classify_intent_node(state: AgentState) -> dict:
    """Classify the user's message intent using Groq LLM.

    This node is the entry point of the LangGraph agent graph. It receives
    the full AgentState, sends the user's message to Groq for classification,
    and returns a partial state update with the classified intent.

    If Groq is unavailable or returns an error, the intent defaults to
    'unknown' and a help message is set as the response.

    Args:
        state: The current agent state containing the user's message.

    Returns:
        A partial state update dict with 'intent' and optionally 'response'
        (for unknown intents) and 'error' (on failures).
    """
    message = state.get("message", "")

    if not message.strip():
        return {
            "intent": "unknown",
            "response": HELP_MESSAGE,
        }

    try:
        settings = get_settings()
        # Use fast model for classification (only needs one word response)
        llm = ChatGroq(
            api_key=settings.groq_api_key,
            model_name=settings.groq_model_fast,
            temperature=0.0,
            max_tokens=20,
        )

        messages = [
            SystemMessage(content=CLASSIFICATION_SYSTEM_PROMPT),
            HumanMessage(content=message),
        ]

        response = llm.invoke(messages)
        intent = _parse_intent(response.content)

        result: dict = {"intent": intent}

        # Requirement 6.3: Return help message for unrecognised intents
        if intent == "unknown":
            result["response"] = HELP_MESSAGE

        logger.info(
            "Intent classified",
            extra={"intent": intent, "message_preview": message[:50]},
        )

        return result

    except Exception as e:
        logger.error(
            "Intent classification failed",
            extra={"error": str(e), "message_preview": message[:50]},
            exc_info=True,
        )
        # Graceful degradation: default to unknown on error
        return {
            "intent": "unknown",
            "response": HELP_MESSAGE,
            "error": f"Intent classification unavailable: {str(e)}",
        }
