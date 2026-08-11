"""Summarise day suggestion logic for the AI timesheet assistant.

This module implements the "What did I do today?" flow. It combines
calendar events and Jira tickets to generate draft timesheet entries.

Requirements:
- 7.1: Retrieve calendar events AND Jira tickets for current day, generate
       one draft per distinct activity, present within 10 seconds.
- 7.2: Each draft includes project name, activity description, and suggested
       duration; requires explicit user approval before persisting.
- 7.6: If no calendar events AND no Jira tickets, inform user and prompt
       manual entry.
- 7.7: If one source unavailable, use remaining source + notify which was unavailable.
- 7.8: If both sources unavailable, inform user and prompt retry or manual entry.
"""

import logging
from datetime import datetime

from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# Default hours for activities where duration cannot be determined
DEFAULT_MEETING_HOURS = 1.0
DEFAULT_TICKET_HOURS = 1.0
MIN_ENTRY_HOURS = 0.25


def _calculate_event_hours(event: dict) -> float:
    """Calculate the duration of a calendar event in hours.

    Attempts to compute from start_time and end_time. Falls back to
    DEFAULT_MEETING_HOURS if times are missing or unparseable.

    Args:
        event: Calendar event dict with optional start_time, end_time fields.

    Returns:
        Duration in hours, rounded to 2 decimal places, minimum 0.25.
    """
    start_time = event.get("start_time")
    end_time = event.get("end_time")

    if not start_time or not end_time:
        return DEFAULT_MEETING_HOURS

    try:
        # Try ISO format parsing
        if isinstance(start_time, str):
            start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        else:
            start = start_time

        if isinstance(end_time, str):
            end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
        else:
            end = end_time

        duration_hours = (end - start).total_seconds() / 3600
        # Ensure reasonable bounds
        duration_hours = round(max(MIN_ENTRY_HOURS, min(duration_hours, 24.0)), 2)
        return duration_hours
    except (ValueError, TypeError, AttributeError):
        logger.warning(
            "Could not parse event times: start=%s, end=%s",
            start_time,
            end_time,
        )
        return DEFAULT_MEETING_HOURS


def _build_entry_from_event(event: dict) -> dict:
    """Build a draft timesheet entry from a calendar event.

    Args:
        event: Calendar event dict with name, start_time, end_time, attendees.

    Returns:
        Draft entry dict with project name, description, hours, source.
    """
    name = event.get("name", "Meeting")
    hours = _calculate_event_hours(event)
    attendees = event.get("attendees", [])

    # Build a useful description
    description = name
    if attendees:
        if isinstance(attendees, list) and len(attendees) > 0:
            # Include first few attendee names for context
            attendee_names = []
            for a in attendees[:3]:
                if isinstance(a, dict):
                    attendee_names.append(a.get("name", a.get("email", "")))
                elif isinstance(a, str):
                    attendee_names.append(a)
            if attendee_names:
                description = f"{name} (with {', '.join(attendee_names)})"
            if len(attendees) > 3:
                description += f" +{len(attendees) - 3} others"

    return {
        "project_name": "Meeting",
        "jira_ref": None,
        "description": description[:500],  # Cap at 500 chars per requirement
        "hours": hours,
        "source": "ai_suggested",
    }


def _build_entry_from_ticket(ticket: dict) -> dict:
    """Build a draft timesheet entry from a Jira ticket.

    Args:
        ticket: Jira ticket dict with ticket_id, summary, story_points, status, sprint_name.

    Returns:
        Draft entry dict with project name, description, hours, jira_ref, source.
    """
    ticket_id = ticket.get("ticket_id", "")
    summary = ticket.get("summary", "Development work")
    story_points = ticket.get("story_points")
    sprint_name = ticket.get("sprint_name", "")

    # Estimate hours from story points if available, otherwise default
    if story_points and story_points > 0:
        # Rough heuristic: assume ~2h per story point for a day's work,
        # but cap at a reasonable amount
        hours = min(round(float(story_points) * 0.5, 2), 8.0)
        hours = max(hours, MIN_ENTRY_HOURS)
    else:
        hours = DEFAULT_TICKET_HOURS

    # Build description from summary
    description = summary[:500]

    # Use sprint name or ticket prefix as project name
    project_name = sprint_name if sprint_name else ticket_id.split("-")[0] if "-" in ticket_id else "Development"

    return {
        "project_name": project_name,
        "jira_ref": ticket_id if ticket_id else None,
        "description": description,
        "hours": hours,
        "source": "ai_suggested",
    }


def _deduplicate_entries(entries: list[dict]) -> list[dict]:
    """Remove duplicate entries based on description similarity and jira_ref.

    If two entries have the same jira_ref, keep the one from the calendar
    (it likely has better time data). If two entries have very similar
    descriptions, merge them.

    Args:
        entries: List of draft entry dicts.

    Returns:
        Deduplicated list of entries.
    """
    seen_refs: dict[str, int] = {}
    seen_descriptions: dict[str, int] = {}
    result: list[dict] = []

    for entry in entries:
        jira_ref = entry.get("jira_ref")
        description = entry.get("description", "").lower().strip()

        # Skip if we've already seen this Jira reference
        if jira_ref and jira_ref in seen_refs:
            # Keep the entry with more hours (likely more accurate)
            existing_idx = seen_refs[jira_ref]
            if entry.get("hours", 0) > result[existing_idx].get("hours", 0):
                result[existing_idx] = entry
            continue

        # Basic description dedup: exact match after lowering
        if description in seen_descriptions:
            existing_idx = seen_descriptions[description]
            # Merge: keep the one with jira_ref if the other doesn't have one
            if entry.get("jira_ref") and not result[existing_idx].get("jira_ref"):
                result[existing_idx] = entry
            continue

        idx = len(result)
        if jira_ref:
            seen_refs[jira_ref] = idx
        if description:
            seen_descriptions[description] = idx
        result.append(entry)

    return result


def _check_source_availability(context: dict, tool_calls: list[dict]) -> dict:
    """Determine which sources are available and which failed.

    Checks tool_calls for failed invocations to distinguish between:
    - "no data" (tool succeeded but returned empty) vs
    - "unavailable" (tool failed/timed out)

    Args:
        context: The gathered context dict from context retrieval node.
        tool_calls: List of tool call records with status fields.

    Returns:
        Dict with keys:
        - calendar_available: bool
        - jira_available: bool
        - calendar_failed_reason: str or None
        - jira_failed_reason: str or None
    """
    calendar_available = True
    jira_available = True
    calendar_failed_reason = None
    jira_failed_reason = None

    for tc in tool_calls:
        if tc.get("tool") == "get_calendar_events" and tc.get("status") == "failed":
            calendar_available = False
            calendar_failed_reason = tc.get("error", "Unknown error")
        elif tc.get("tool") == "get_jira_tickets" and tc.get("status") == "failed":
            jira_available = False
            jira_failed_reason = tc.get("error", "Unknown error")

    return {
        "calendar_available": calendar_available,
        "jira_available": jira_available,
        "calendar_failed_reason": calendar_failed_reason,
        "jira_failed_reason": jira_failed_reason,
    }


def generate_day_suggestions(state: AgentState) -> dict:
    """Generate timesheet suggestions from calendar events and Jira tickets.

    This is the core suggestion logic for the "summarise_day" intent. It:
    1. Checks source availability from tool_calls
    2. Builds draft entries from available data
    3. Deduplicates entries
    4. Handles error cases (no data, partial data, both unavailable)

    Args:
        state: The current AgentState with context, tool_calls, and user_id.

    Returns:
        Partial state update with draft_entries, confirmation_required, and response.
    """
    context = state.get("context", {})
    tool_calls = state.get("tool_calls", [])

    # Determine source availability
    availability = _check_source_availability(context, tool_calls)
    calendar_available = availability["calendar_available"]
    jira_available = availability["jira_available"]
    calendar_failed_reason = availability["calendar_failed_reason"]
    jira_failed_reason = availability["jira_failed_reason"]

    # Requirement 7.8: Both sources unavailable
    if not calendar_available and not jira_available:
        logger.warning(
            "Both calendar and Jira sources unavailable for summarise_day"
        )
        return {
            "confirmation_required": False,
            "draft_entries": [],
            "response": (
                "I wasn't able to retrieve your activity data — both your calendar "
                "and Jira were unavailable. "
                "You can try again in a few minutes, or tell me about your day "
                "and I'll help you create timesheet entries manually."
            ),
            "follow_up_count": 0,
            "missing_params": [],
        }

    # Gather data from available sources
    calendar_events = context.get("calendar_events", [])
    jira_tickets = context.get("jira_tickets", [])

    # Build notification about unavailable sources (Requirement 7.7)
    source_notifications: list[str] = []
    if not calendar_available:
        source_notifications.append(
            f"Note: Your calendar was unavailable ({calendar_failed_reason}), "
            "so these suggestions are based only on your Jira activity."
        )
    if not jira_available:
        source_notifications.append(
            f"Note: Jira was unavailable ({jira_failed_reason}), "
            "so these suggestions are based only on your calendar events."
        )

    # Requirement 7.6: No data from either source
    if not calendar_events and not jira_tickets:
        no_data_response = (
            "I didn't find any calendar events or Jira activity for today. "
            "Could you describe what you worked on? I'll help you create "
            "timesheet entries from your description."
        )
        if source_notifications:
            no_data_response = "\n".join(source_notifications) + "\n\n" + no_data_response
        return {
            "confirmation_required": False,
            "draft_entries": [],
            "response": no_data_response,
            "follow_up_count": 0,
            "missing_params": [],
        }

    # Build draft entries from available data
    entries: list[dict] = []

    for event in calendar_events:
        entry = _build_entry_from_event(event)
        entries.append(entry)

    for ticket in jira_tickets:
        entry = _build_entry_from_ticket(ticket)
        entries.append(entry)

    # Deduplicate across sources
    entries = _deduplicate_entries(entries)

    # Add entry_date (today) to each entry
    from datetime import date
    today_str = date.today().isoformat()
    for entry in entries:
        entry["entry_date"] = today_str

    # Build a conversational response (single message, no cards)
    response_lines: list[str] = []

    if source_notifications:
        response_lines.extend(source_notifications)
        response_lines.append("")

    # Schedule section
    meeting_entries = [e for e in entries if e.get("project_name") == "Meeting"]
    jira_entries = [e for e in entries if e.get("jira_ref")]

    total_hours = sum(e.get("hours", 0) for e in entries)

    response_lines.append("📅 **Your schedule for today:**\n")

    if meeting_entries:
        for entry in meeting_entries:
            hours = entry.get("hours", 0)
            desc = entry.get("description", "")
            response_lines.append(f"• {desc} — {hours}h")
        response_lines.append("")

    if not meeting_entries and not jira_entries:
        response_lines.append("No meetings or tasks scheduled.\n")

    # Jira section
    if jira_entries:
        response_lines.append("🎫 **Pending Jira tickets:**\n")
        for entry in jira_entries:
            ref = entry.get("jira_ref", "")
            desc = entry.get("description", "")
            project = entry.get("project_name", "")
            status = "To Do"  # Default status from Jira
            response_lines.append(f"• [{ref}] {desc} (Sprint: {project}, Status: {status})")
        response_lines.append("")

    response_lines.append(f"📊 **Total estimated hours:** {total_hours}h")
    response_lines.append("\nI've automatically logged these as timesheet entries for today. Let me know if you need any changes!")

    logger.info(
        "Generated %d suggestions for summarise_day (calendar=%d, jira=%d)",
        len(entries),
        len(calendar_events),
        len(jira_tickets),
    )

    # Present entries as drafts requiring explicit user confirmation (Req 7.2)
    return {
        "confirmation_required": True,
        "draft_entries": entries,
        "response": "\n".join(response_lines),
        "follow_up_count": 0,
        "missing_params": [],
    }
