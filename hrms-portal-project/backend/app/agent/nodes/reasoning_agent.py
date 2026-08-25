"""Reasoning Agent node for the autonomous timesheet pipeline.

This node categorizes collected activities, applies story-point mapping,
deduplicates calendar/Teams overlaps, computes meeting and dev hours,
and integrates with AgentMemoryService for historical pattern matching.

This is a pure data-processing node — no LLM calls needed for the
categorization/mapping logic. Keeps it deterministic and testable.

Requirements:
- 2.1: Categorize activities into meeting, development, code_review, manual_activity
- 2.2: Compute total meeting hours from actual event durations
- 2.3: Identify development activities from Jira tickets (In Progress / Done)
- 2.4: Include ticket ID, summary, and estimated hours for each dev activity
- 2.5: Deduplicate calendar events and Teams meetings by name/overlapping time
- 3.1: Apply story-point mapping to estimate dev hours
- 3.4: Exclude tickets without story points from auto-estimation, mark as manual input
- 3.5: Calculate meeting hours from actual start/end times
- 6.1: Parse distinct activities from free-text follow-up and assign estimated hours
- 6.2: Present parsed activities with estimated hours for confirmation
- 6.3: Declare target complete when parsed activities fill the gap
- 8.5: Integrate with AgentMemoryService for historical pattern matching
"""

import logging
import re
from datetime import datetime

from app.agent.models import (
    AnalyzedActivity,
    CalendarActivity,
    JiraActivity,
    TeamsActivity,
)
from app.agent.services.config_service import AgentConfigService
from app.agent.services.memory_service import AgentMemoryService
from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# Patterns used to identify code review activities
CODE_REVIEW_PATTERNS = [
    "code review",
    "code-review",
    "pr review",
    "pull request",
    "review pr",
    "cr ",
    "peer review",
]

# Jira statuses that qualify as development activities
DEV_STATUSES = {"In Progress", "Done"}


def _compute_calendar_hours(event: CalendarActivity) -> float:
    """Compute meeting duration in decimal hours from calendar event times.

    Args:
        event: A CalendarActivity with start_time and end_time ISO strings.

    Returns:
        Duration in decimal hours, or 0.0 if times are invalid.
    """
    try:
        start = datetime.fromisoformat(event["start_time"])
        end = datetime.fromisoformat(event["end_time"])
        duration_seconds = (end - start).total_seconds()
        if duration_seconds <= 0:
            return 0.0
        return round(duration_seconds / 3600.0, 2)
    except (ValueError, TypeError, KeyError):
        return 0.0


def _compute_teams_hours(activity: TeamsActivity) -> float:
    """Compute meeting duration in decimal hours from Teams duration_minutes.

    Args:
        activity: A TeamsActivity with duration_minutes.

    Returns:
        Duration in decimal hours.
    """
    try:
        minutes = activity.get("duration_minutes", 0)
        if minutes <= 0:
            return 0.0
        return round(minutes / 60.0, 2)
    except (TypeError, AttributeError):
        return 0.0


def _normalize_name(name: str) -> str:
    """Normalize an event/meeting name for comparison.

    Strips whitespace and lowercases for fuzzy matching.
    """
    return name.strip().lower()


def _times_overlap(
    start1: str, end1: str, start2: str, duration_minutes: int
) -> bool:
    """Check if a calendar event and a Teams meeting have overlapping time windows.

    Args:
        start1: Calendar event start (ISO datetime).
        end1: Calendar event end (ISO datetime).
        start2: Teams meeting start (ISO datetime).
        duration_minutes: Teams meeting duration in minutes.

    Returns:
        True if the time windows overlap.
    """
    try:
        cal_start = datetime.fromisoformat(start1)
        cal_end = datetime.fromisoformat(end1)
        teams_start = datetime.fromisoformat(start2)
        from datetime import timedelta

        teams_end = teams_start + timedelta(minutes=duration_minutes)

        # Overlap: one starts before the other ends
        return cal_start < teams_end and teams_start < cal_end
    except (ValueError, TypeError):
        return False


def _is_duplicate(event: CalendarActivity, teams: TeamsActivity) -> bool:
    """Determine if a calendar event and Teams meeting are duplicates.

    Duplicates share similar names AND overlapping time windows.

    Args:
        event: A CalendarActivity.
        teams: A TeamsActivity.

    Returns:
        True if the two represent the same meeting.
    """
    cal_name = _normalize_name(event.get("event_name", ""))
    teams_name = _normalize_name(teams.get("meeting_name", ""))

    # Check name similarity: one contains the other or they are equal
    if not cal_name or not teams_name:
        return False

    names_match = cal_name == teams_name or cal_name in teams_name or teams_name in cal_name

    if not names_match:
        return False

    # Check time overlap
    return _times_overlap(
        event.get("start_time", ""),
        event.get("end_time", ""),
        teams.get("start_time", ""),
        teams.get("duration_minutes", 0),
    )


def _is_code_review(description: str) -> bool:
    """Check if an activity description matches code review patterns.

    Args:
        description: The activity description or summary.

    Returns:
        True if the description matches a code review pattern.
    """
    desc_lower = description.lower()
    return any(pattern in desc_lower for pattern in CODE_REVIEW_PATTERNS)


def _deduplicate_meetings(
    calendar_activities: list[CalendarActivity],
    teams_activities: list[TeamsActivity],
) -> tuple[list[CalendarActivity], list[TeamsActivity]]:
    """Remove duplicate meetings between calendar and Teams sources.

    When a calendar event and Teams meeting match by name and time overlap,
    we keep only the calendar event (more precise timing). The Teams meeting
    is removed from further processing.

    Args:
        calendar_activities: List of calendar events.
        teams_activities: List of Teams meetings.

    Returns:
        Tuple of (calendar_events_to_keep, teams_meetings_to_keep).
    """
    teams_to_remove: set[int] = set()

    for cal_event in calendar_activities:
        for idx, teams_meeting in enumerate(teams_activities):
            if idx in teams_to_remove:
                continue
            if _is_duplicate(cal_event, teams_meeting):
                teams_to_remove.add(idx)
                logger.debug(
                    "Deduplication: removing Teams meeting '%s' (duplicate of calendar event '%s')",
                    teams_meeting.get("meeting_name", ""),
                    cal_event.get("event_name", ""),
                )

    remaining_teams = [
        t for idx, t in enumerate(teams_activities) if idx not in teams_to_remove
    ]

    return calendar_activities, remaining_teams


def _categorize_jira_activities(
    jira_activities: list[JiraActivity],
    story_point_mapping: dict[float, float],
    historical_hours: dict[str, float],
) -> list[AnalyzedActivity]:
    """Categorize and estimate hours for Jira activities.

    Tickets with status 'In Progress' or 'Done' are categorized as
    'development' (or 'code_review' if the summary matches review patterns).
    Story-point mapping is applied for hour estimation. Tickets without
    story points are marked as needing manual input.

    Args:
        jira_activities: List of raw Jira activities.
        story_point_mapping: Configured SP-to-hours mapping.
        historical_hours: Dict of description -> typical_hours from memory.

    Returns:
        List of AnalyzedActivity dicts for Jira-sourced activities.
    """
    results: list[AnalyzedActivity] = []

    for ticket in jira_activities:
        status = ticket.get("status", "")
        summary = ticket.get("summary", "")
        ticket_id = ticket.get("ticket_id", "")
        story_points = ticket.get("story_points")

        # Only In Progress or Done qualify as development activities
        if status not in DEV_STATUSES:
            # Non-dev statuses → manual_activity
            results.append(
                AnalyzedActivity(
                    source="jira",
                    category="manual_activity",
                    description=summary,
                    hours=0.0,
                    jira_ref=ticket_id,
                    confidence="low",
                    note=f"Status '{status}' does not qualify for auto-estimation",
                )
            )
            continue

        # Determine category: code_review or development
        category = "code_review" if _is_code_review(summary) else "development"

        # Estimate hours from story points
        if story_points is not None and story_points > 0:
            estimated_hours = story_point_mapping.get(float(story_points), 0.0)
            if estimated_hours > 0:
                results.append(
                    AnalyzedActivity(
                        source="jira",
                        category=category,
                        description=summary,
                        hours=estimated_hours,
                        jira_ref=ticket_id,
                        confidence="high",
                        note=None,
                    )
                )
            else:
                # Story points exist but not in the mapping — try historical
                hist_hours = historical_hours.get(summary, 0.0)
                if hist_hours > 0:
                    results.append(
                        AnalyzedActivity(
                            source="jira",
                            category=category,
                            description=summary,
                            hours=hist_hours,
                            jira_ref=ticket_id,
                            confidence="medium",
                            note=f"Estimated from historical data ({story_points} SP not in mapping)",
                        )
                    )
                else:
                    results.append(
                        AnalyzedActivity(
                            source="jira",
                            category=category,
                            description=summary,
                            hours=0.0,
                            jira_ref=ticket_id,
                            confidence="low",
                            note="No story points - manual input needed",
                        )
                    )
        else:
            # No story points (None or 0) → exclude from auto-estimation
            # Try historical pattern matching
            hist_hours = historical_hours.get(summary, 0.0)
            if hist_hours > 0:
                results.append(
                    AnalyzedActivity(
                        source="jira",
                        category=category,
                        description=summary,
                        hours=hist_hours,
                        jira_ref=ticket_id,
                        confidence="medium",
                        note="Estimated from historical data (no story points assigned)",
                    )
                )
            else:
                results.append(
                    AnalyzedActivity(
                        source="jira",
                        category=category,
                        description=summary,
                        hours=0.0,
                        jira_ref=ticket_id,
                        confidence="low",
                        note="No story points - manual input needed",
                    )
                )

    return results


def _categorize_calendar_activities(
    calendar_activities: list[CalendarActivity],
) -> list[AnalyzedActivity]:
    """Categorize calendar events as meetings and compute hours from durations.

    All calendar events are categorized as 'meeting' with hours derived
    from (end_time - start_time).

    Args:
        calendar_activities: List of calendar events (after deduplication).

    Returns:
        List of AnalyzedActivity dicts for calendar-sourced meetings.
    """
    results: list[AnalyzedActivity] = []

    for event in calendar_activities:
        # Skip all-day events (they are not actual meetings with countable hours)
        if event.get("is_all_day", False):
            continue

        hours = _compute_calendar_hours(event)
        event_name = event.get("event_name", "Calendar event")

        results.append(
            AnalyzedActivity(
                source="calendar",
                category="meeting",
                description=event_name,
                hours=hours,
                jira_ref=None,
                confidence="high",
                note=None,
            )
        )

    return results


def _categorize_teams_activities(
    teams_activities: list[TeamsActivity],
) -> list[AnalyzedActivity]:
    """Categorize Teams meetings and compute hours from duration_minutes.

    All Teams activities are categorized as 'meeting' with hours derived
    from duration_minutes / 60.

    Args:
        teams_activities: List of Teams meetings (after deduplication).

    Returns:
        List of AnalyzedActivity dicts for Teams-sourced meetings.
    """
    results: list[AnalyzedActivity] = []

    for meeting in teams_activities:
        hours = _compute_teams_hours(meeting)
        meeting_name = meeting.get("meeting_name", "Teams meeting")

        results.append(
            AnalyzedActivity(
                source="teams_call",
                category="meeting",
                description=meeting_name,
                hours=hours,
                jira_ref=None,
                confidence="high",
                note=None,
            )
        )

    return results


async def _get_historical_hours(
    memory_service: AgentMemoryService | None,
    user_id: str,
    jira_activities: list[JiraActivity],
) -> dict[str, float]:
    """Query AgentMemoryService for historical hour estimates.

    For each Jira ticket summary, looks up similar historical activities
    to provide hour estimation when story points are unavailable.

    Args:
        memory_service: The memory service instance (may be None).
        user_id: The user's identifier.
        jira_activities: Jira activities to look up.

    Returns:
        Dict mapping description -> typical_hours from historical data.
    """
    historical: dict[str, float] = {}

    if memory_service is None:
        return historical

    for ticket in jira_activities:
        summary = ticket.get("summary", "")
        if not summary:
            continue
        try:
            similar = await memory_service.get_similar_activities(user_id, summary)
            if similar:
                # Use the most frequent match's hours
                historical[summary] = similar[0]["hours"]
        except Exception as e:
            logger.warning(
                "Failed to get historical data for '%s': %s", summary, e
            )

    return historical


async def reasoning_agent_node(
    state: AgentState,
    config_service: AgentConfigService | None = None,
    memory_service: AgentMemoryService | None = None,
) -> dict:
    """Analyze collected activities: categorize, deduplicate, estimate hours.

    This node performs the following steps:
    1. Deduplicate calendar events and Teams meetings by name/time overlap
    2. Retrieve historical patterns from AgentMemoryService
    3. Categorize Jira activities (development/code_review/manual) with SP mapping
    4. Categorize calendar and Teams activities as meetings with computed hours
    5. Compute total_meeting_hours and total_dev_hours
    6. Return analyzed_activities and hour totals

    Args:
        state: The current AgentState with collected activities from all sources.
        config_service: Optional config service for story-point mapping.
                        If None, a default instance is created.
        memory_service: Optional memory service for historical pattern matching.
                        If None, historical matching is skipped.

    Returns:
        Partial state update with analyzed_activities, total_meeting_hours, total_dev_hours.
    """
    user_id = state.get("user_id", "")

    logger.info("Reasoning Agent: starting activity analysis for user=%s", user_id)

    # Retrieve raw activities from state
    jira_activities: list[JiraActivity] = state.get("jira_activities", [])
    calendar_activities: list[CalendarActivity] = state.get("calendar_activities", [])
    teams_activities: list[TeamsActivity] = state.get("teams_activities", [])

    logger.info(
        "Reasoning Agent: processing %d Jira, %d Calendar, %d Teams activities",
        len(jira_activities),
        len(calendar_activities),
        len(teams_activities),
    )

    # Step 1: Deduplicate calendar/Teams meetings
    deduped_calendar, deduped_teams = _deduplicate_meetings(
        calendar_activities, teams_activities
    )

    logger.info(
        "Reasoning Agent: after dedup — %d calendar, %d Teams meetings",
        len(deduped_calendar),
        len(deduped_teams),
    )

    # Step 2: Get story-point mapping from config
    if config_service is None:
        config_service = AgentConfigService()
    story_point_mapping = config_service.get_story_point_mapping()

    # Step 3: Get historical patterns from memory service
    historical_hours = await _get_historical_hours(
        memory_service, user_id, jira_activities
    )

    # Step 4: Categorize all activities
    jira_analyzed = _categorize_jira_activities(
        jira_activities, story_point_mapping, historical_hours
    )
    calendar_analyzed = _categorize_calendar_activities(deduped_calendar)
    teams_analyzed = _categorize_teams_activities(deduped_teams)

    # Step 5: Combine all analyzed activities
    all_analyzed: list[AnalyzedActivity] = (
        jira_analyzed + calendar_analyzed + teams_analyzed
    )

    # Step 6: Compute totals
    total_meeting_hours = round(
        sum(
            a["hours"]
            for a in all_analyzed
            if a["category"] == "meeting"
        ),
        2,
    )

    total_dev_hours = round(
        sum(
            a["hours"]
            for a in all_analyzed
            if a["category"] in ("development", "code_review")
        ),
        2,
    )

    logger.info(
        "Reasoning Agent: analysis complete — %d activities, "
        "meeting_hours=%.2f, dev_hours=%.2f",
        len(all_analyzed),
        total_meeting_hours,
        total_dev_hours,
    )

    return {
        "analyzed_activities": all_analyzed,
        "total_meeting_hours": total_meeting_hours,
        "total_dev_hours": total_dev_hours,
    }


# --- Follow-Up Response Parsing ---
# Patterns for parsing "activity - hours" or "activity for hours" from free text.
# Matches forms like:
#   "code review - 2 hours"
#   "worked on API design for 1.5 hours"
#   "bug fixing - 1h"
#   "documentation 2.5 hrs"
_HOURS_PATTERN = re.compile(
    r"(?:for\s+)?(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b",
    re.IGNORECASE,
)

# Pattern to match "I worked on X for Y hours" style sentences
_WORKED_ON_PATTERN = re.compile(
    r"(?:I\s+)?(?:worked\s+on|did|spent\s+(?:time\s+)?on)\s+(.+?)(?:\s+for\s+(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h))",
    re.IGNORECASE,
)

# Pattern to match "X - Y hours" style entries
_DASH_PATTERN = re.compile(
    r"^(.+?)\s*[-–—]\s*(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)?\s*$",
    re.IGNORECASE,
)


def _split_activities_text(text: str) -> list[str]:
    """Split free-text into distinct activity segments.

    Handles multiple activities separated by commas, "and", newlines,
    semicolons, or bullet points.

    Args:
        text: The raw user text describing activities.

    Returns:
        List of individual activity strings (stripped, non-empty).
    """
    # First split by newlines
    lines = text.strip().split("\n")

    segments: list[str] = []
    for line in lines:
        line = line.strip()
        # Remove bullet point prefixes (-, *, •, numbered)
        line = re.sub(r"^[\-\*•]\s*", "", line)
        line = re.sub(r"^\d+[\.\)]\s*", "", line)

        if not line:
            continue

        # Split by semicolons
        parts = line.split(";")
        for part in parts:
            part = part.strip()
            if not part:
                continue

            # Split by " and " only if not inside an hours expression
            # e.g., "bug fixing and code review - 2 hours" should NOT be split
            # but "bug fixing for 1h and code review for 2h" SHOULD be split
            if re.search(r"\b(?:for\s+)?\d+(?:\.\d+)?\s*(?:hours?|hrs?|h)\b.*\band\b", part, re.IGNORECASE):
                # Has hours before "and" — split on "and"
                sub_parts = re.split(r"\s*\band\b\s*", part)
                segments.extend(p.strip() for p in sub_parts if p.strip())
            elif re.search(r"\band\b", part, re.IGNORECASE) and "," in part:
                # Contains both "and" and comma — treat commas + "and" as separators
                part_replaced = re.sub(r"\s*\band\b\s*", ",", part)
                sub_parts = part_replaced.split(",")
                segments.extend(p.strip() for p in sub_parts if p.strip())
            else:
                # Check for comma-separated items (only if there's no hours in the full segment)
                if "," in part and not _DASH_PATTERN.match(part):
                    sub_parts = part.split(",")
                    # Only split if all parts look like distinct activities
                    # (more than 1 word each or match patterns)
                    if all(len(p.strip().split()) >= 1 for p in sub_parts if p.strip()):
                        segments.extend(p.strip() for p in sub_parts if p.strip())
                    else:
                        segments.append(part)
                else:
                    segments.append(part)

    return segments


def _parse_single_activity(text: str) -> tuple[str, float | None]:
    """Parse a single activity segment into (description, hours_or_None).

    Attempts to extract hours from patterns like:
      - "code review - 2 hours"
      - "worked on API for 1.5h"
      - "bug fixing 2 hrs"

    Args:
        text: A single activity description potentially containing hours.

    Returns:
        Tuple of (cleaned description, parsed hours or None if not found).
    """
    # Try "worked on X for Y hours" pattern first
    worked_match = _WORKED_ON_PATTERN.search(text)
    if worked_match:
        desc = worked_match.group(1).strip()
        hours = float(worked_match.group(2))
        return desc, hours

    # Try "X - Y hours" pattern
    dash_match = _DASH_PATTERN.match(text)
    if dash_match:
        desc = dash_match.group(1).strip()
        hours_str = dash_match.group(2)
        hours = float(hours_str)
        return desc, hours

    # Try generic hours pattern (e.g., "code review 2 hours" or "code review for 2h")
    hours_match = _HOURS_PATTERN.search(text)
    if hours_match:
        hours = float(hours_match.group(1))
        # Remove the hours portion from description
        desc = text[: hours_match.start()].strip()
        # Also remove trailing "for" or dash
        desc = re.sub(r"\s*(?:for|[-–—])\s*$", "", desc).strip()
        if desc:
            return desc, hours

    # No hours found — return the text as description, hours unknown
    # Clean up any "I worked on" prefix
    cleaned = re.sub(
        r"^(?:I\s+)?(?:worked\s+on|did|spent\s+(?:time\s+)?on)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()
    return cleaned if cleaned else text.strip(), None


async def _get_historical_hours_for_descriptions(
    memory_service: AgentMemoryService | None,
    user_id: str,
    descriptions: list[str],
) -> dict[str, float]:
    """Query AgentMemoryService for historical hour estimates for activity descriptions.

    Args:
        memory_service: The memory service instance (may be None).
        user_id: The user's identifier.
        descriptions: Activity descriptions to look up.

    Returns:
        Dict mapping description -> typical_hours from historical data.
    """
    historical: dict[str, float] = {}

    if memory_service is None:
        return historical

    for desc in descriptions:
        if not desc:
            continue
        try:
            similar = await memory_service.get_similar_activities(user_id, desc)
            if similar:
                historical[desc] = similar[0]["hours"]
        except Exception as e:
            logger.warning(
                "Failed to get historical hours for follow-up activity '%s': %s",
                desc,
                e,
            )

    return historical


async def parse_follow_up_response(
    state: AgentState,
    memory_service: AgentMemoryService | None = None,
) -> dict:
    """Parse free-text follow-up response into distinct activities with estimated hours.

    Called when the user provides free-text describing additional activities
    after a gap was identified by the Compliance Agent. Parses distinct
    activities from the text, assigns hours (from explicit mentions, historical
    data, or equal distribution of remaining time), and returns the parsed
    activities.

    Parsing strategies (in priority order):
    1. Explicit hours mentioned: "I worked on X for Y hours" or "X - Y hours"
    2. Historical data: Use memory_service.get_similar_activities() for known patterns
    3. Equal distribution: Split remaining_hours equally among activities without hours

    Requirements:
    - 6.1: Parse distinct activities from free-text and assign estimated hours
    - 6.2: Present parsed activities for confirmation (via state update)
    - 6.3: Recalculate totals to determine if daily target is reached
    - 8.5: Use AgentMemoryService for historical estimation improvement

    Args:
        state: The current AgentState containing the user's follow-up message
               and current hour totals (remaining_hours, total_dev_hours, etc.).
        memory_service: Optional memory service for historical pattern matching.
                        If None, historical matching is skipped.

    Returns:
        Partial state update dict with:
        - follow_up_activities: List of AnalyzedActivity dicts for parsed activities
        - total_dev_hours: Updated total (existing + follow-up dev hours)
        - remaining_hours: Recalculated gap against daily target
    """
    user_id = state.get("user_id", "")
    message = state.get("message", "")
    remaining_hours = state.get("remaining_hours", 0.0)
    current_total_dev_hours = state.get("total_dev_hours", 0.0)
    total_meeting_hours = state.get("total_meeting_hours", 0.0)

    logger.info(
        "Reasoning Agent (follow-up): parsing response for user=%s, "
        "remaining_hours=%.2f, message='%s'",
        user_id,
        remaining_hours,
        message[:100],
    )

    if not message.strip():
        logger.warning("Reasoning Agent (follow-up): empty message, no activities parsed")
        return {
            "follow_up_activities": [],
            "total_dev_hours": current_total_dev_hours,
            "remaining_hours": remaining_hours,
        }

    # Step 1: Split the text into individual activity segments
    segments = _split_activities_text(message)

    if not segments:
        logger.warning(
            "Reasoning Agent (follow-up): could not parse any segments from message"
        )
        return {
            "follow_up_activities": [],
            "total_dev_hours": current_total_dev_hours,
            "remaining_hours": remaining_hours,
        }

    logger.info(
        "Reasoning Agent (follow-up): found %d activity segment(s)", len(segments)
    )

    # Step 2: Parse each segment into (description, hours_or_None)
    parsed_items: list[tuple[str, float | None]] = []
    for segment in segments:
        desc, hours = _parse_single_activity(segment)
        if desc:
            parsed_items.append((desc, hours))

    if not parsed_items:
        logger.warning(
            "Reasoning Agent (follow-up): no valid activities after parsing"
        )
        return {
            "follow_up_activities": [],
            "total_dev_hours": current_total_dev_hours,
            "remaining_hours": remaining_hours,
        }

    # Step 3: Get historical hours for items without explicit hours
    descriptions_needing_hours = [
        desc for desc, hours in parsed_items if hours is None
    ]
    historical_hours = await _get_historical_hours_for_descriptions(
        memory_service, user_id, descriptions_needing_hours
    )

    # Step 4: Assign hours to each activity
    # Track items that still need hours after historical lookup
    activities_with_hours: list[tuple[str, float, str]] = []  # (desc, hours, confidence)
    activities_without_hours: list[str] = []

    for desc, explicit_hours in parsed_items:
        if explicit_hours is not None and explicit_hours > 0:
            activities_with_hours.append((desc, explicit_hours, "high"))
        elif desc in historical_hours and historical_hours[desc] > 0:
            activities_with_hours.append((desc, historical_hours[desc], "medium"))
        else:
            activities_without_hours.append(desc)

    # Step 5: Distribute remaining hours equally among activities without explicit hours
    hours_already_assigned = sum(h for _, h, _ in activities_with_hours)
    hours_left_for_distribution = max(0.0, remaining_hours - hours_already_assigned)

    if activities_without_hours:
        if hours_left_for_distribution > 0:
            equal_share = round(
                hours_left_for_distribution / len(activities_without_hours), 2
            )
        else:
            # No remaining hours to distribute; assign a minimal estimate (1 hour each)
            equal_share = 1.0

        for desc in activities_without_hours:
            activities_with_hours.append((desc, equal_share, "low"))

    # Step 6: Create AnalyzedActivity entries for follow-up activities
    follow_up_activities: list[AnalyzedActivity] = []
    for desc, hours, confidence in activities_with_hours:
        note = None
        if confidence == "medium":
            note = "Hours estimated from historical data"
        elif confidence == "low":
            note = "Hours estimated (no explicit value provided)"

        follow_up_activities.append(
            AnalyzedActivity(
                source="user_input",
                category="manual_activity",
                description=desc,
                hours=round(hours, 2),
                jira_ref=None,
                confidence=confidence,
                note=note,
            )
        )

    # Step 7: Recalculate totals
    follow_up_total_hours = round(
        sum(a["hours"] for a in follow_up_activities), 2
    )
    updated_total_dev_hours = round(
        current_total_dev_hours + follow_up_total_hours, 2
    )

    # Recalculate remaining hours using the config default (8.0) if not available from state
    from app.agent.services.config_service import AgentConfigService as _ConfigService

    required_daily_hours = _ConfigService().get_required_daily_hours()
    updated_remaining_hours = round(
        required_daily_hours - (total_meeting_hours + updated_total_dev_hours), 2
    )

    logger.info(
        "Reasoning Agent (follow-up): parsed %d activities, "
        "follow_up_hours=%.2f, updated_dev_hours=%.2f, remaining=%.2f",
        len(follow_up_activities),
        follow_up_total_hours,
        updated_total_dev_hours,
        updated_remaining_hours,
    )

    return {
        "follow_up_activities": follow_up_activities,
        "total_dev_hours": updated_total_dev_hours,
        "remaining_hours": updated_remaining_hours,
    }
