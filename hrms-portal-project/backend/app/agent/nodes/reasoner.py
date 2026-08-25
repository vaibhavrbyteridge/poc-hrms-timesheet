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
import re
from datetime import date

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

IMPORTANT CONTEXT RULES:
1. When user says "log it", "log these", "log them", "submit these", etc., look at the CONVERSATION HISTORY to find what activities were previously mentioned or listed.
2. Activities mentioned in conversation (like meetings, tasks, completed work) should be extracted and converted to draft entries.
3. If the user lists specific activities (e.g., "I completed: Meeting A - 1h, Task B - 2h"), create entries for ALL of them.
4. NEVER say activities are "already logged" unless they actually appear in the timesheet_entries context with the same details.
5. Check existing timesheet_entries to avoid creating duplicates.

When parameters are missing, identify which ones are needed.

For write operations (create_entry, update_entry):
- Extract or infer parameters from the message and conversation context.
- If user lists multiple activities, create draft entries for EACH one.
- Use calendar_events for meeting durations when available.
- If parameters are missing and cannot be inferred from context, list them clearly.
- If all parameters are present or can be inferred, generate draft timesheet entries as JSON.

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
When creating entries from conversation context, use today's date if not specified.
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
        parts.append(f"ALREADY LOGGED timesheet entries (DO NOT duplicate these): {json.dumps(context['timesheet_entries'][:10])}")
    else:
        parts.append("No timesheet entries logged yet for today.")

    conversation_history = state.get("conversation_history", [])
    if conversation_history:
        recent = conversation_history[-5:]
        history_text = "\n".join(
            f"  {msg.get('role', 'user')}: {msg.get('content', '')}"
            for msg in recent
        )
        parts.append(f"Recent conversation (IMPORTANT - extract activities mentioned here if user wants to log them):\n{history_text}")

    follow_up_count = state.get("follow_up_count", 0)
    if follow_up_count > 0:
        parts.append(f"Follow-up questions asked so far: {follow_up_count}")
        missing = state.get("missing_params", [])
        if missing:
            parts.append(f"Previously identified missing parameters: {', '.join(missing)}")

    return "\n\n".join(parts)


def _parse_activities_from_message(message: str, existing_entries: list[dict]) -> list[dict]:
    """Parse activities directly from user's message when they list completed work.
    
    This handles cases like:
    - "I have completed working on: • Upskilling call — 3.0h • 1:1 with Team Lead — 0.5h"
    - "Log these: Meeting A - 2h, Task B - 1h"
    
    Args:
        message: The user's message containing activity list.
        existing_entries: Already logged timesheet entries to avoid duplicates.
        
    Returns:
        List of draft entry dicts, or empty list if no activities found.
    """
    activities = []
    today_str = date.today().isoformat()
    
    # Get descriptions of existing entries for duplicate detection
    existing_descriptions = {
        entry.get("description", "").lower().strip() 
        for entry in existing_entries
    }
    
    # Split message into lines for better parsing
    lines = message.replace('•', '\n•').replace('*', '\n*').split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Remove leading bullet points, numbers, etc.
        line = re.sub(r'^[\-\*•]\s*', '', line).strip()
        line = re.sub(r'^\d+[\.\)]\s*', '', line).strip()
        
        if not line or len(line) < 3:
            continue
        
        # Pattern: "Activity — 3.0h" or "Activity - 2h" or "Activity - 1.5 hours"
        # Use a non-greedy match for description to handle multiple dashes
        match = re.match(
            r'(.+?)\s*[—–-]\s*(\d+(?:\.\d+)?)\s*h(?:ours?)?\s*$',
            line,
            re.IGNORECASE
        )
        
        if not match:
            # Try: "Activity for 2 hours"
            match = re.match(
                r'(.+?)\s+for\s+(\d+(?:\.\d+)?)\s*h(?:ours?)?\s*$',
                line,
                re.IGNORECASE
            )
        
        if not match:
            continue
            
        description = match.group(1).strip()
        
        # Clean up description - remove trailing dashes if there's a nested pattern
        # e.g., "Sprint Planning - Sprint 15" should stay as is
        
        try:
            hours = float(match.group(2))
        except (ValueError, IndexError):
            continue
            
        if hours <= 0 or hours > 24:
            continue
        
        if not description or len(description) < 2:
            continue
        
        # Check for duplicates (case-insensitive)
        desc_lower = description.lower().strip()
        if desc_lower in existing_descriptions:
            logger.info(f"Skipping duplicate activity: {description}")
            continue
        
        # Check for Jira reference in description (e.g., "[SCRUM-123] task name" or "SCRUM-123 task")
        jira_ref = None
        jira_match = re.search(r'\[?([A-Z]+-\d+)\]?', description)
        if jira_match:
            jira_ref = jira_match.group(1)
            # Clean description if it starts with Jira ref
            description = re.sub(r'^\[?' + re.escape(jira_ref) + r'\]?\s*', '', description).strip()
        
        # Skip if description is now empty after cleaning
        if not description:
            description = jira_ref if jira_ref else "Activity"
        
        activities.append({
            "entry_date": today_str,
            "jira_ref": jira_ref,
            "description": description[:500],
            "hours": round(hours, 2),
            "source": "ai_suggested",
        })
        
        # Add to existing descriptions to prevent duplicates in same batch
        existing_descriptions.add(desc_lower)
    
    return activities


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
        message = state.get("message", "")
        context = state.get("context", {})
        existing_entries = context.get("timesheet_entries", [])
        
        # For create_entry intent, first try to parse activities directly from message
        # This handles cases like "I have completed: • Meeting A — 2h • Task B — 1h"
        if is_write and intent == "create_entry":
            direct_activities = _parse_activities_from_message(message, existing_entries)
            if direct_activities:
                # Found activities in message, create entries directly
                total_hours = sum(a.get("hours", 0) for a in direct_activities)
                entry_count = len(direct_activities)
                
                response_lines = [
                    f"I found {entry_count} {'activity' if entry_count == 1 else 'activities'} "
                    f"totaling {total_hours}h. Here's what I'll log:\n"
                ]
                for entry in direct_activities:
                    jira_ref = entry.get("jira_ref")
                    desc = entry.get("description", "Activity")
                    hours = entry.get("hours", 0)
                    if jira_ref:
                        response_lines.append(f"• [{jira_ref}] {desc} — {hours}h")
                    else:
                        response_lines.append(f"• {desc} — {hours}h")
                
                logger.info(
                    "Parsed %d activities directly from user message for user=%s",
                    entry_count,
                    state.get("user_id", "")
                )
                
                return {
                    "confirmation_required": True,
                    "draft_entries": direct_activities,
                    "response": "\n".join(response_lines),
                    "follow_up_count": 0,
                    "missing_params": [],
                }
        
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
