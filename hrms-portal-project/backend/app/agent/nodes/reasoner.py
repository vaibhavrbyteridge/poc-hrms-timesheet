"""Reasoning node using Groq LLM for the AI timesheet assistant.

This node receives the classified intent and gathered context, then uses
Groq to reason about the data and determine the appropriate action:
- For write operations (create_entry, update_entry): generates draft entries,
  sets confirmation_required=True, and routes to the confirmation node.
- For read operations (query_entries, summarise_day, general_question):
  generates a response directly.
- Implements follow-up question logic: if parameters are missing, asks up to
  3 consecutive follow-up questions before responding with a cannot-complete message.

Requirements: 6.4, 6.5, 14.1
"""

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.agent.state import AgentState
from app.config import get_settings

logger = logging.getLogger(__name__)

# Maximum consecutive follow-up questions before giving up (Requirement 6.5)
MAX_FOLLOW_UPS = 3

# Write operation intents that require confirmation before persistence
WRITE_INTENTS = {"create_entry", "update_entry"}

# Required parameters per intent type
REQUIRED_PARAMS = {
    "create_entry": ["entry_date", "jira_ref", "description", "hours"],
    "update_entry": ["entry_id"],
    "query_entries": [],
    "summarise_day": [],
    "general_question": [],
}

REASONING_SYSTEM_PROMPT = """You are a reasoning engine for a timesheet management AI assistant.
You receive the user's message, classified intent, and gathered context data.

Your job is to:
1. Analyze the user's request and available context.
2. Determine if all required parameters are present to fulfill the request.
3. Generate an appropriate response or draft timesheet entries.

Intent types:
- create_entry: User wants to create a timesheet entry. Required: entry_date, jira_ref, description, hours
- update_entry: User wants to update an entry. Required: entry_id (plus fields to update)
- query_entries: User wants to view their timesheet entries.
- summarise_day: User wants to know what they did today.
- general_question: User has a general question about timesheets.

When parameters are missing, identify which ones are needed.

For write operations (create_entry, update_entry):
- Extract or infer parameters from the message and conversation context.
- If parameters are missing, list them clearly.
- If all parameters are present, generate draft timesheet entries as JSON.

For read operations (query_entries, summarise_day, general_question):
- Generate a helpful response based on the available context data.

IMPORTANT: Respond in valid JSON format with the following structure:
{
  "has_all_params": true/false,
  "missing_params": ["param1", "param2"],
  "draft_entries": [{"entry_date": "...", "jira_ref": "...", "description": "...", "hours": ..., "source": "ai_suggested"}],
  "response": "Your response text here",
  "follow_up_question": "Question to ask user if params are missing"
}

For read operations, set has_all_params to true and provide the response directly.
For draft_entries, always set source to "ai_suggested".
"""


def _build_context_message(state: AgentState) -> str:
    """Build a context string from the current agent state for the LLM."""
    parts = []
    parts.append(f"User message: {state.get('message', '')}")
    parts.append(f"Classified intent: {state.get('intent', 'unknown')}")

    context = state.get("context", {})
    if context.get("calendar_events"):
        parts.append(f"Calendar events today: {json.dumps(context['calendar_events'][:10])}")
    if context.get("jira_tickets"):
        parts.append(f"Jira tickets: {json.dumps(context['jira_tickets'][:10])}")
    if context.get("timesheet_entries"):
        parts.append(f"Existing timesheet entries: {json.dumps(context['timesheet_entries'][:10])}")

    conversation_history = state.get("conversation_history", [])
    if conversation_history:
        recent = conversation_history[-5:]
        history_text = "\n".join(
            f"  {msg.get('role', 'user')}: {msg.get('content', '')}"
            for msg in recent
        )
        parts.append(f"Recent conversation:\n{history_text}")

    follow_up_count = state.get("follow_up_count", 0)
    if follow_up_count > 0:
        parts.append(f"Follow-up questions asked so far: {follow_up_count}")
        missing = state.get("missing_params", [])
        if missing:
            parts.append(f"Previously identified missing parameters: {', '.join(missing)}")

    return "\n\n".join(parts)


def _parse_reasoning_response(response_text: str) -> dict:
    """Parse the LLM JSON response, with fallback for malformed output."""
    try:
        # Try to extract JSON from the response
        text = response_text.strip()
        # Handle cases where LLM wraps JSON in markdown code blocks
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (``` markers)
            json_lines = []
            in_block = False
            for line in lines:
                if line.strip().startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.strip() == "```" and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            text = "\n".join(json_lines)

        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        # Fallback: treat the whole response as text
        return {
            "has_all_params": True,
            "missing_params": [],
            "draft_entries": [],
            "response": response_text,
            "follow_up_question": None,
        }


async def reasoning_node(state: AgentState) -> dict:
    """Reason about gathered context and determine next action.

    Uses Groq LLM to analyze the user's request against available context.
    For write operations, generates draft entries and sets confirmation_required.
    For read operations, generates a response directly.
    Implements follow-up question logic per Requirements 6.4, 6.5.

    For the summarise_day intent, delegates to the dedicated suggestion
    logic in summarise_day.py (Requirements 7.1, 7.2, 7.6, 7.7, 7.8).

    Args:
        state: The current AgentState with intent, context, and conversation history.

    Returns:
        Partial state update dict.
    """
    intent = state.get("intent")
    follow_up_count = state.get("follow_up_count", 0)
    is_write = intent in WRITE_INTENTS

    # Requirement 7.1: Dedicated summarise_day logic
    if intent == "summarise_day":
        from app.agent.nodes.summarise_day import generate_day_suggestions
        return generate_day_suggestions(state)

    # Requirement 6.5: After 3 consecutive follow-ups, respond with cannot-complete
    if follow_up_count >= MAX_FOLLOW_UPS:
        missing = state.get("missing_params", [])
        cannot_complete_msg = (
            "I'm unable to complete this request. I've asked for clarification "
            f"multiple times but I'm still missing the following information: "
            f"{', '.join(missing) if missing else 'required parameters'}. "
            "Please provide all the details in a single message and try again."
        )
        return {
            "response": cannot_complete_msg,
            "confirmation_required": False,
            "missing_params": missing,
        }

    try:
        settings = get_settings()
        llm = ChatGroq(
            api_key=settings.groq_api_key,
            model_name=settings.groq_model,
            temperature=0.1,
            max_tokens=1024,
        )

        context_message = _build_context_message(state)

        messages = [
            SystemMessage(content=REASONING_SYSTEM_PROMPT),
            HumanMessage(content=context_message),
        ]

        response = llm.invoke(messages)
        parsed = _parse_reasoning_response(response.content)

        has_all_params = parsed.get("has_all_params", True)
        missing_params = parsed.get("missing_params", [])
        draft_entries = parsed.get("draft_entries", [])
        response_text = parsed.get("response", "")
        follow_up_question = parsed.get("follow_up_question")

        # Handle missing parameters for write operations (Requirement 6.4)
        if is_write and not has_all_params and missing_params:
            new_follow_up_count = follow_up_count + 1

            # Check if we've hit the limit after this follow-up
            if new_follow_up_count >= MAX_FOLLOW_UPS:
                cannot_complete_msg = (
                    "I'm unable to complete this request. After several attempts, "
                    f"I'm still missing: {', '.join(missing_params)}. "
                    "Please provide all the required details in a single message."
                )
                return {
                    "response": cannot_complete_msg,
                    "confirmation_required": False,
                    "follow_up_count": new_follow_up_count,
                    "missing_params": missing_params,
                }

            # Ask a follow-up question
            question = follow_up_question or (
                f"I need a bit more information to complete this request. "
                f"Could you provide: {', '.join(missing_params)}?"
            )
            return {
                "response": question,
                "confirmation_required": False,
                "follow_up_count": new_follow_up_count,
                "missing_params": missing_params,
            }

        # Write operation with all parameters present
        if is_write and has_all_params:
            return {
                "confirmation_required": True,
                "draft_entries": draft_entries,
                "response": response_text,
                "follow_up_count": 0,
                "missing_params": [],
            }

        # Read operation — generate response directly
        return {
            "confirmation_required": False,
            "response": response_text,
            "follow_up_count": 0,
            "missing_params": [],
        }

    except Exception as e:
        logger.error(
            "Reasoning node failed",
            extra={"error": str(e), "intent": intent},
            exc_info=True,
        )
        return {
            "response": (
                "I encountered an issue while processing your request. "
                "Please try again or rephrase your message."
            ),
            "error": f"Reasoning failed: {str(e)}",
            "confirmation_required": False,
        }
