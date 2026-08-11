"""Planner Agent node for the autonomous timesheet pipeline.

This node is the entry point of the autonomous pipeline sub-graph. It parses
the target date from the user's message and prepares a collection plan describing
which data sources should be queried.

Requirements:
- 1.1: Orchestrate parallel data collection without asking clarifying questions
- 1.5: Pass combined activity data to the Reasoning Agent within 10 seconds
"""

import logging
import re
from datetime import date, datetime, timedelta

from app.agent.state import AgentState

logger = logging.getLogger(__name__)

# Patterns for date extraction from user messages
_RELATIVE_DATE_KEYWORDS: dict[str, int] = {
    "today": 0,
    "yesterday": -1,
    "day before yesterday": -2,
}

# ISO date pattern: YYYY-MM-DD
_ISO_DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")

# Common date formats: "January 15", "Jan 15", "15th January", "15 Jan", etc.
_MONTH_NAMES = (
    "january|february|march|april|may|june|"
    "july|august|september|october|november|december|"
    "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
)
_NAMED_DATE_PATTERN = re.compile(
    rf"\b(?:(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_NAMES}))\b"
    rf"|\b(?:({_MONTH_NAMES})\s+(\d{{1,2}})(?:st|nd|rd|th)?)\b",
    re.IGNORECASE,
)

# Month name to number mapping
_MONTH_MAP: dict[str, int] = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def _parse_target_date(message: str) -> date:
    """Extract a target date from the user's message.

    Supports:
    - Relative keywords: "today", "yesterday", "day before yesterday"
    - ISO format: "2024-01-15"
    - Named dates: "January 15", "15th Jan", "Jan 15", "15 January"
    - Default: today if no recognizable date is found

    Args:
        message: The user's natural language message.

    Returns:
        A date object representing the target date.
    """
    lower_message = message.lower().strip()
    today = date.today()

    # Check relative keywords (longest match first to handle "day before yesterday")
    for keyword, offset in sorted(
        _RELATIVE_DATE_KEYWORDS.items(), key=lambda x: -len(x[0])
    ):
        if keyword in lower_message:
            return today + timedelta(days=offset)

    # Check ISO date format (YYYY-MM-DD)
    iso_match = _ISO_DATE_PATTERN.search(message)
    if iso_match:
        try:
            return date.fromisoformat(iso_match.group(1))
        except ValueError:
            pass

    # Check named date patterns ("January 15", "15th Jan", etc.)
    named_match = _NAMED_DATE_PATTERN.search(message)
    if named_match:
        try:
            # Pattern has two alternatives: "day month" or "month day"
            if named_match.group(1) and named_match.group(2):
                day_num = int(named_match.group(1))
                month_name = named_match.group(2).lower()
            elif named_match.group(3) and named_match.group(4):
                month_name = named_match.group(3).lower()
                day_num = int(named_match.group(4))
            else:
                raise ValueError("No groups matched")

            month_num = _MONTH_MAP.get(month_name)
            if month_num and 1 <= day_num <= 31:
                # Assume current year; if the date is in the future by more than
                # 30 days, use previous year
                year = today.year
                target = date(year, month_num, day_num)
                if (target - today).days > 30:
                    target = date(year - 1, month_num, day_num)
                return target
        except (ValueError, TypeError):
            pass

    # Default to today
    logger.debug(
        "No recognizable date found in message, defaulting to today: %s",
        message[:80],
    )
    return today


def _build_collection_plan() -> dict:
    """Build the collection plan describing which sources to query.

    Currently all sources are always included. This could be extended
    to check user preferences or available integrations.

    Returns:
        A dict describing the data sources to query.
    """
    return {
        "sources": ["jira", "calendar", "teams"],
        "parallel": True,
    }


async def planner_agent_node(state: AgentState) -> dict:
    """Parse the target date from the user message and prepare the collection plan.

    This is the first node in the autonomous pipeline sub-graph. It:
    1. Extracts the target date from the user's natural language message
    2. Builds a collection plan specifying which data sources to query
    3. Returns a partial state update with target_date and collection_plan

    The node does NOT ask clarifying questions (Requirement 1.1). If the date
    cannot be determined, it defaults to today.

    Args:
        state: The current AgentState with user_id and message.

    Returns:
        Partial state update with target_date (ISO string) and collection_plan.
    """
    message = state.get("message", "")
    user_id = state.get("user_id", "")

    target_date = _parse_target_date(message)
    collection_plan = _build_collection_plan()

    logger.info(
        "Planner Agent: target_date=%s, sources=%s, user=%s",
        target_date.isoformat(),
        collection_plan["sources"],
        user_id,
    )

    return {
        "target_date": target_date.isoformat(),
        "collection_plan": collection_plan,
    }
