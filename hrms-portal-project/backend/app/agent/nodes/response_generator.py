"""Response generation node for the AI timesheet assistant.

This node is the final step in the LangGraph agent graph. It formats
the final response text to send back to the user. It handles various
scenarios including errors, unknown intents, follow-up questions,
confirmation results, normal responses, and autonomous pipeline output.

Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 6.3, 6.4, 6.5, 10.1, 10.2, 10.3, 10.4, 10.5
"""

import logging
import re

from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# Help message for unrecognised intents (Requirement 6.3)
HELP_MESSAGE = (
    "I'm not sure what you're asking. I can help you with:\n"
    "- Creating timesheet entries\n"
    "- Querying your timesheet history\n"
    "- Updating existing entries\n"
    "- Summarising your day's activities\n"
    "- Checking your KPI and KRA progress\n"
    "- Answering general questions about timesheets"
)


def _get_user_first_name(state: AgentState) -> str:
    """Extract the user's first name from state for personalization.

    Checks user_preferences for a stored name, falls back to user_id.

    Args:
        state: The current AgentState.

    Returns:
        The user's first name, or an empty string if unavailable.
    """
    # Check user_preferences for a name field
    prefs = state.get("user_preferences") or {}
    if isinstance(prefs, dict):
        # Try common name fields
        for key in ("first_name", "name", "display_name"):
            name = prefs.get(key, "")
            if name:
                # Return the first part if it's a full name
                return name.split()[0]

    # Fallback: try context for user info
    context = state.get("context") or {}
    if isinstance(context, dict):
        user_info = context.get("user_info") or context.get("user") or {}
        if isinstance(user_info, dict):
            for key in ("first_name", "name", "display_name"):
                name = user_info.get(key, "")
                if name:
                    return name.split()[0]

    return ""


def _format_meetings_section(analyzed_activities: list[dict]) -> tuple[str, float]:
    """Format the meetings section as a bulleted list with total hours.

    Args:
        analyzed_activities: List of AnalyzedActivity dicts.

    Returns:
        Tuple of (formatted meetings string, total meeting hours).
    """
    meetings = [
        a for a in analyzed_activities if a.get("category") == "meeting"
    ]

    if not meetings:
        return "", 0.0

    total_hours = round(sum(m.get("hours", 0.0) for m in meetings), 1)

    lines = [f"**Meetings** ({total_hours}h total):"]
    for meeting in meetings:
        desc = meeting.get("description", "Meeting")
        hours = meeting.get("hours", 0.0)
        lines.append(f"• {desc} — {hours}h")

    return "\n".join(lines), total_hours


def _format_development_section(analyzed_activities: list[dict]) -> tuple[str, float]:
    """Format the development section as a bulleted list with ticket IDs and total hours.

    Args:
        analyzed_activities: List of AnalyzedActivity dicts.

    Returns:
        Tuple of (formatted development string, total dev hours).
    """
    dev_activities = [
        a for a in analyzed_activities
        if a.get("category") in ("development", "code_review")
    ]

    if not dev_activities:
        return "", 0.0

    total_hours = round(sum(d.get("hours", 0.0) for d in dev_activities), 1)

    lines = [f"**Development** ({total_hours}h total):"]
    for activity in dev_activities:
        desc = activity.get("description", "Development task")
        hours = activity.get("hours", 0.0)
        jira_ref = activity.get("jira_ref")
        if jira_ref:
            lines.append(f"• [{jira_ref}] {desc} — {hours}h")
        else:
            lines.append(f"• {desc} — {hours}h")

    return "\n".join(lines), total_hours


def _format_kpi_reminder(state: AgentState) -> str:
    """Format a KPI/KRA reminder section if there are incomplete KPIs.

    Args:
        state: The current AgentState with context containing kpi_data.

    Returns:
        Formatted KPI reminder string, or empty string if no KPIs to remind about.
    """
    context = state.get("context") or {}
    kpi_data = context.get("kpi_data") or state.get("kpi_data") or {}

    if not kpi_data.get("has_active_quarter"):
        return ""

    incomplete_mandatory = kpi_data.get("incomplete_mandatory", [])
    incomplete_optional = kpi_data.get("incomplete_optional", [])
    days_remaining = kpi_data.get("days_remaining", 0)
    quarter_name = kpi_data.get("quarter_name", "")
    progress = kpi_data.get("progress_percentage", 0)
    status = kpi_data.get("status", "")

    # Only show reminder if there are incomplete KPIs
    if not incomplete_mandatory and not incomplete_optional:
        return ""

    lines = []
    lines.append("")
    lines.append("**KPI/KRA Reminder** ({} - {} days remaining):".format(quarter_name, days_remaining))

    if incomplete_mandatory:
        lines.append("")
        lines.append("Required KPIs pending:")
        for kpi in incomplete_mandatory[:3]:  # Show up to 3 mandatory
            lines.append(f"  • {kpi}")
        if len(incomplete_mandatory) > 3:
            lines.append(f"  • ... and {len(incomplete_mandatory) - 3} more")

    if incomplete_optional and len(incomplete_mandatory) < 3:
        lines.append("")
        lines.append("Optional KPIs pending:")
        for kpi in incomplete_optional[:2]:  # Show up to 2 optional
            lines.append(f"  • {kpi}")
        if len(incomplete_optional) > 2:
            lines.append(f"  • ... and {len(incomplete_optional) - 2} more")

    lines.append("")
    lines.append(f"Progress: {progress}% complete ({status})")

    # Add urgency message if at risk
    if status in ("At Risk", "Behind") and incomplete_mandatory:
        lines.append("")
        lines.append("Action needed: Complete your mandatory KPIs before the quarter ends.")

    return "\n".join(lines)


def _format_summary_line(
    total_meeting_hours: float,
    total_dev_hours: float,
    remaining_hours: float,
) -> str:
    """Format the summary line with total and remaining hours.

    Args:
        total_meeting_hours: Total meeting hours.
        total_dev_hours: Total development hours.
        remaining_hours: Hours remaining against daily target.

    Returns:
        Formatted summary line string.
    """
    total_identified = round(total_meeting_hours + total_dev_hours, 1)
    remaining = round(max(remaining_hours, 0.0), 1)
    return f"**Total: {total_identified}h identified** | Remaining: {remaining}h"


def _build_adaptive_card(
    analyzed_activities: list[dict],
    total_meeting_hours: float,
    total_dev_hours: float,
    user_name: str,
) -> dict:
    """Build Adaptive Card JSON payload with activity summary and action buttons.

    The card includes a summary of activities and Approve, Edit, Reject, Cancel
    buttons for user interaction.

    Args:
        analyzed_activities: List of AnalyzedActivity dicts.
        total_meeting_hours: Total meeting hours.
        total_dev_hours: Total development hours.
        user_name: User's first name for personalization.

    Returns:
        Adaptive Card JSON as a dict.
    """
    total_hours = round(total_meeting_hours + total_dev_hours, 1)

    # Build body content
    body = []

    # Header
    greeting = f"Hi {user_name}, " if user_name else ""
    body.append({
        "type": "TextBlock",
        "text": f"{greeting}your timesheet is ready for approval!",
        "weight": "Bolder",
        "size": "Medium",
    })

    # Meetings section
    meetings = [a for a in analyzed_activities if a.get("category") == "meeting"]
    if meetings:
        body.append({
            "type": "TextBlock",
            "text": f"Meetings ({total_meeting_hours}h total)",
            "weight": "Bolder",
            "spacing": "Medium",
        })
        for meeting in meetings:
            desc = meeting.get("description", "Meeting")
            hours = meeting.get("hours", 0.0)
            body.append({
                "type": "TextBlock",
                "text": f"• {desc} — {hours}h",
                "spacing": "Small",
            })

    # Development section
    dev_activities = [
        a for a in analyzed_activities
        if a.get("category") in ("development", "code_review")
    ]
    if dev_activities:
        body.append({
            "type": "TextBlock",
            "text": f"Development ({total_dev_hours}h total)",
            "weight": "Bolder",
            "spacing": "Medium",
        })
        for activity in dev_activities:
            desc = activity.get("description", "Development task")
            hours = activity.get("hours", 0.0)
            jira_ref = activity.get("jira_ref")
            text = f"• [{jira_ref}] {desc} — {hours}h" if jira_ref else f"• {desc} — {hours}h"
            body.append({
                "type": "TextBlock",
                "text": text,
                "spacing": "Small",
            })

    # Summary
    body.append({
        "type": "TextBlock",
        "text": f"Total: {total_hours}h",
        "weight": "Bolder",
        "spacing": "Medium",
    })

    # Build the Adaptive Card
    card = {
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": body,
        "actions": [
            {"type": "Action.Submit", "title": "Approve", "data": {"action": "approve"}},
            {"type": "Action.Submit", "title": "Edit", "data": {"action": "edit"}},
            {"type": "Action.Submit", "title": "Reject", "data": {"action": "reject"}},
            {"type": "Action.Submit", "title": "Cancel", "data": {"action": "cancel"}},
        ],
    }

    return card


def _generate_autonomous_response(state: AgentState) -> dict | None:
    """Generate a response for the autonomous pipeline (summarise_day intent).

    This function handles the response format when the autonomous pipeline
    has produced analyzed_activities. It formats meetings, development work,
    a summary line, personalizes with the user's name, includes KPI reminders,
    and generates an Adaptive Card when the timesheet is complete.

    Args:
        state: The current AgentState with autonomous pipeline fields populated.

    Returns:
        Partial state update dict with response (and adaptive_card_payload if complete),
        or None if this is not an autonomous pipeline response.
    """
    intent = state.get("intent")
    analyzed_activities = state.get("analyzed_activities")

    # Only handle autonomous pipeline case
    if intent != "summarise_day" or not analyzed_activities:
        return None

    # Personalization: get user's first name (Requirement 5.1)
    user_name = _get_user_first_name(state)

    # Format sections (Requirements 5.2, 5.3)
    meetings_section, _ = _format_meetings_section(analyzed_activities)
    dev_section, _ = _format_development_section(analyzed_activities)

    # Get computed totals from state
    total_meeting_hours = state.get("total_meeting_hours", 0.0)
    total_dev_hours = state.get("total_dev_hours", 0.0)
    remaining_hours = state.get("remaining_hours", 0.0)
    is_timesheet_complete = state.get("is_timesheet_complete", False)

    # Summary line (Requirement 5.4)
    summary_line = _format_summary_line(total_meeting_hours, total_dev_hours, remaining_hours)

    # KPI reminder section
    kpi_reminder = _format_kpi_reminder(state)

    # Build full response text
    parts = []

    # Greeting with user's name (Requirement 5.1)
    if user_name:
        parts.append(f"Hi {user_name}, here's your day summary:")
    else:
        parts.append("Here's your day summary:")

    parts.append("")  # blank line

    if meetings_section:
        parts.append(meetings_section)
        parts.append("")

    if dev_section:
        parts.append(dev_section)
        parts.append("")

    parts.append(summary_line)

    # If not complete, add follow-up question (Requirements 5.5, 5.6)
    if not is_timesheet_complete and remaining_hours > 0:
        total_identified = round(total_meeting_hours + total_dev_hours, 1)
        remaining = round(remaining_hours, 1)
        parts.append("")
        parts.append(
            f"I found {total_identified}h of activity. There are still "
            f"{remaining}h unaccounted for. What did you work on during that time?"
        )

    # Add KPI reminder at the end
    if kpi_reminder:
        parts.append(kpi_reminder)

    response_text = "\n".join(parts)

    # Build result
    result: dict = {"response": response_text}

    # Generate Adaptive Card when timesheet is complete (Requirement 6.4)
    if is_timesheet_complete:
        adaptive_card = _build_adaptive_card(
            analyzed_activities,
            total_meeting_hours,
            total_dev_hours,
            user_name,
        )
        result["adaptive_card_payload"] = adaptive_card

    return result


# --- Behavioral Guards (Requirements 10.1, 10.2, 10.3, 10.4, 10.5) ---

# Guard 1: Banned generic hour-count phrases (Req 10.1)
_BANNED_HOUR_PHRASES = [
    "how many hours did you work",
    "how many hours",
    "what are your hours",
    "how long did you work",
    "how many hours have you worked",
    "how many hours were you working",
]

# Guard 2: Identity-asking patterns (Req 10.5)
_IDENTITY_ASKING_PATTERNS = [
    r"what(?:'s| is) your name",
    r"who are you\??",
    r"what should I call you",
    r"can you tell me your name",
    r"may I (?:know|have) your name",
]


def _check_non_timesheet_request(state: AgentState) -> bool:
    """Check if the current request is not timesheet-related.

    Guard 1 (Req 10.4): The agent should only respond to timesheet-related
    requests. Non-timesheet intents that make it past classification are rejected.

    Args:
        state: The current AgentState.

    Returns:
        True if the request is non-timesheet and should be rejected.
    """
    intent = state.get("intent")
    # The intent classifier already handles most cases. This guard catches
    # any "unknown" or unclassified intents that slip through.
    # Known timesheet intents are: create_entry, query_entries, update_entry,
    # summarise_day, general_question (about timesheets).
    timesheet_intents = {
        "create_entry",
        "query_entries",
        "update_entry",
        "summarise_day",
        "general_question",
        "unknown",  # handled by HELP_MESSAGE already
    }
    if intent and intent not in timesheet_intents:
        return True
    return False


def _strip_identity_questions(response: str) -> str:
    """Remove any questions asking the user to identify themselves.

    Guard 2 (Req 10.5): The agent should use the user's known identity
    from stored context and never ask "What is your name?" type questions.

    Args:
        response: The response text to check.

    Returns:
        The response text with identity-asking questions removed.
    """
    modified = response
    for pattern in _IDENTITY_ASKING_PATTERNS:
        # Remove sentences containing identity-asking patterns
        modified = re.sub(
            r"[^.!?\n]*" + pattern + r"[^.!?\n]*[.!?\n]?",
            "",
            modified,
            flags=re.IGNORECASE,
        )
    # Clean up any extra whitespace from removals
    modified = re.sub(r"\n{3,}", "\n\n", modified).strip()
    return modified


def _strip_generic_hour_questions(response: str) -> str:
    """Remove generic hour-count questions from response text.

    Guard 3 (Req 10.1): The agent must never ask "How many hours did you work?"
    or equivalent generic questions. It should instead use contextual phrasing.

    Args:
        response: The response text to check.

    Returns:
        The response text with generic hour-count questions removed.
    """
    modified = response
    for phrase in _BANNED_HOUR_PHRASES:
        # Remove sentences containing banned phrases
        modified = re.sub(
            r"[^.!?\n]*" + re.escape(phrase) + r"[^.!?\n]*[.!?\n]?",
            "",
            modified,
            flags=re.IGNORECASE,
        )
    # Clean up any extra whitespace from removals
    modified = re.sub(r"\n{3,}", "\n\n", modified).strip()
    return modified


def _strip_questions_when_complete(response: str, state: AgentState) -> str:
    """Remove clarifying questions when the timesheet is already complete.

    Guard 4 (Req 10.2): When sufficient data is available (is_timesheet_complete
    is True), the response should not contain follow-up questions.

    Args:
        response: The response text to check.
        state: The current AgentState.

    Returns:
        The response text with questions removed if timesheet is complete.
    """
    is_complete = state.get("is_timesheet_complete", False)
    if not is_complete:
        return response

    # Remove lines that end with a question mark (these are follow-up questions)
    lines = response.split("\n")
    filtered_lines = [
        line for line in lines
        if not line.strip().endswith("?")
    ]
    return "\n".join(filtered_lines).strip()


def _validate_gap_response_has_numbers(response: str, state: AgentState) -> str:
    """Ensure gap-related responses contain specific numeric values.

    Guard 5 (Req 10.3): When the agent asks follow-up questions, it should
    include specific numbers (hours identified, hours remaining), not generic
    questions.

    Args:
        response: The response text to check.
        state: The current AgentState.

    Returns:
        The response text, potentially augmented with missing numeric context.
    """
    remaining_hours = state.get("remaining_hours", 0.0)
    is_complete = state.get("is_timesheet_complete", False)

    # Only applies when there's a gap
    if is_complete or remaining_hours <= 0:
        return response

    # Check if response already contains numeric values
    has_numbers = bool(re.search(r"\d+\.?\d*\s*h", response, re.IGNORECASE))

    if not has_numbers and "?" in response:
        # The response has a question but no numeric context — add it
        total_meeting_hours = state.get("total_meeting_hours", 0.0)
        total_dev_hours = state.get("total_dev_hours", 0.0)
        total_identified = round(total_meeting_hours + total_dev_hours, 1)
        remaining = round(remaining_hours, 1)
        context_prefix = (
            f"I found {total_identified}h of activity. "
            f"There are still {remaining}h unaccounted for. "
        )
        logger.warning(
            "Behavioral guard: gap response missing numeric values, adding context."
        )
        return context_prefix + response

    return response


def _apply_behavioral_guards(response: str, state: AgentState) -> str:
    """Apply all behavioral guards to the response before returning it.

    This is the final safety net that catches any non-compliant output
    from upstream nodes. It validates and sanitizes the response text.

    Guards applied:
    1. Non-timesheet rejection (handled at node level via early return)
    2. No identity-asking questions (Req 10.5)
    3. No generic hour-count questions (Req 10.1)
    4. No clarifying questions when data is sufficient (Req 10.2)
    5. Gap responses contain specific numeric values (Req 10.3)

    Args:
        response: The generated response text.
        state: The current AgentState.

    Returns:
        The sanitized response text with guards applied.
    """
    original = response

    # Guard 2: Strip identity-asking questions
    response = _strip_identity_questions(response)
    if response != original:
        logger.warning(
            "Behavioral guard triggered: removed identity-asking question from response."
        )

    # Guard 3: Strip generic hour-count questions
    before_hour_check = response
    response = _strip_generic_hour_questions(response)
    if response != before_hour_check:
        logger.warning(
            "Behavioral guard triggered: removed generic hour-count question from response."
        )

    # Guard 4: Strip questions when timesheet is complete
    before_complete_check = response
    response = _strip_questions_when_complete(response, state)
    if response != before_complete_check:
        logger.warning(
            "Behavioral guard triggered: removed questions from complete timesheet response."
        )

    # Guard 5: Ensure gap responses have numeric values
    before_gap_check = response
    response = _validate_gap_response_has_numbers(response, state)
    if response != before_gap_check:
        logger.warning(
            "Behavioral guard triggered: added numeric context to gap response."
        )

    return response


def response_generation_node(state: AgentState) -> dict:
    """Generate the final response text to send back to the user.

    This node examines the current state and produces an appropriate
    response message. It handles multiple scenarios:

    1. Error state: Returns a user-friendly error message.
    2. Unknown intent: Returns the help message listing supported actions.
    3. Follow-up questions: Returns the follow-up question as the response.
    4. Confirmation rejected: Returns a message about the cancelled operation.
    5. Persistence complete: Returns a success confirmation message.
    6. Normal response: Returns the response generated by the reasoning node.

    Args:
        state: The current AgentState with response, error, and other fields.

    Returns:
        Partial state update dict with the formatted 'response' field.
    """
    error = state.get("error")
    intent = state.get("intent")
    response = state.get("response", "")

    # Guard 1 (Req 10.4): Reject non-timesheet requests early
    if _check_non_timesheet_request(state):
        logger.warning(
            "Behavioral guard triggered: non-timesheet request rejected",
            extra={"intent": intent},
        )
        return {"response": HELP_MESSAGE}

    # Handle autonomous pipeline response (summarise_day with analyzed_activities)
    # This must come before the general error/response handling to avoid conflicts.
    autonomous_response = _generate_autonomous_response(state)
    if autonomous_response is not None:
        # Apply behavioral guards to the autonomous response text
        guarded_response = _apply_behavioral_guards(
            autonomous_response["response"], state
        )
        autonomous_response["response"] = guarded_response
        return autonomous_response

    # Handle error state
    if error:
        logger.warning("Generating error response", extra={"error": error})
        # If there's already a user-facing response set, use it
        if response:
            return {"response": _apply_behavioral_guards(response, state)}
        return {
            "response": (
                "I encountered an issue while processing your request. "
                "Please try again or rephrase your message."
            )
        }

    # Handle unknown intent (Requirement 6.3)
    if intent == "unknown":
        return {"response": response if response else HELP_MESSAGE}

    # Handle confirmation rejection
    if state.get("confirmation_required") and state.get("user_confirmed") is False:
        if not response:
            return {
                "response": (
                    "No problem, I've cancelled that operation. "
                    "Let me know if you'd like to make any changes or try something else."
                )
            }

    # Handle successful persistence
    if state.get("user_confirmed") is True:
        draft_entries = state.get("draft_entries", [])
        if draft_entries and not response:
            entry_count = len(draft_entries)
            suffix = "entry" if entry_count == 1 else "entries"
            return {
                "response": (
                    f"Done! I've saved {entry_count} timesheet {suffix} for you. "
                    "They've been recorded with source 'ai_suggested'."
                )
            }

    # Handle follow-up questions (the response already contains the question)
    missing_params = state.get("missing_params", [])
    if missing_params and response:
        return {"response": _apply_behavioral_guards(response, state)}

    # Normal response — use whatever was set by the reasoning node
    if response:
        return {"response": _apply_behavioral_guards(response, state)}

    # Fallback for empty response
    logger.warning(
        "Response generation reached fallback",
        extra={"intent": intent},
    )
    return {
        "response": "I've processed your request. Is there anything else I can help with?"
    }
