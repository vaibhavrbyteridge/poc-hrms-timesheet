"""Agent Memory Service for persisting and retrieving user preferences, patterns, and conversations.

Provides async operations against the agent_memory table via SQLAlchemy.
Used by the autonomous pipeline to personalize interactions and improve
estimation accuracy over time.

Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
"""

import logging
from datetime import datetime

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.models import ActivityPattern, HistoricalEntry, UserPreferences
from app.models.agent_memory import AgentMemory

logger = logging.getLogger(__name__)


class AgentMemoryService:
    """Service for managing agent memory persistence.

    Stores and retrieves user preferences, activity patterns, conversation
    history, and historical entries using the agent_memory table.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an async database session.

        Args:
            session: An active SQLAlchemy async session.
        """
        self._session = session

    async def get_user_preferences(self, user_id: str) -> UserPreferences:
        """Retrieve stored user preferences.

        Returns default preferences if none are stored for the user.

        Args:
            user_id: The user's unique identifier.

        Returns:
            UserPreferences dict with the user's stored or default preferences.
        """
        stmt = select(AgentMemory).where(
            and_(
                AgentMemory.user_id == user_id,
                AgentMemory.memory_type == "preference",
                AgentMemory.key == "user_preferences",
            )
        )
        result = await self._session.execute(stmt)
        record = result.scalar_one_or_none()

        if record is None:
            return UserPreferences(
                common_projects=[],
                typical_categories=[],
                preferred_format="detailed",
                common_jira_tickets=[],
            )

        value = record.value
        return UserPreferences(
            common_projects=value.get("common_projects", []),
            typical_categories=value.get("typical_categories", []),
            preferred_format=value.get("preferred_format", "detailed"),
            common_jira_tickets=value.get("common_jira_tickets", []),
        )

    async def store_user_preferences(self, user_id: str, prefs: UserPreferences) -> None:
        """Persist user preferences (upsert).

        Creates a new record if none exists, or updates the existing one.

        Args:
            user_id: The user's unique identifier.
            prefs: The user preferences to store.
        """
        stmt = select(AgentMemory).where(
            and_(
                AgentMemory.user_id == user_id,
                AgentMemory.memory_type == "preference",
                AgentMemory.key == "user_preferences",
            )
        )
        result = await self._session.execute(stmt)
        record = result.scalar_one_or_none()

        value = dict(prefs)

        if record is None:
            new_record = AgentMemory(
                user_id=user_id,
                memory_type="preference",
                key="user_preferences",
                value=value,
            )
            self._session.add(new_record)
        else:
            record.value = value
            record.updated_at = datetime.utcnow()

        await self._session.flush()

    async def get_activity_patterns(self, user_id: str) -> list[ActivityPattern]:
        """Retrieve all stored activity patterns for a user.

        Patterns represent recurring activities detected from historical
        timesheet data, used for proactive suggestions.

        Args:
            user_id: The user's unique identifier.

        Returns:
            List of ActivityPattern dicts for the user.
        """
        stmt = select(AgentMemory).where(
            and_(
                AgentMemory.user_id == user_id,
                AgentMemory.memory_type == "pattern",
            )
        )
        result = await self._session.execute(stmt)
        records = result.scalars().all()

        patterns: list[ActivityPattern] = []
        for record in records:
            value = record.value
            patterns.append(
                ActivityPattern(
                    description_pattern=value.get("description_pattern", ""),
                    typical_hours=value.get("typical_hours", 0.0),
                    frequency=value.get("frequency", 0),
                    last_used=value.get("last_used", ""),
                )
            )

        return patterns

    async def store_conversation(self, user_id: str, messages: list[dict]) -> None:
        """Persist a conversation session for a user.

        Stores the conversation with a timestamp-based key so that
        multiple conversations are retained in history.

        Args:
            user_id: The user's unique identifier.
            messages: List of message dicts (role, content) from the conversation.
        """
        key = f"conversation_{datetime.utcnow().isoformat()}"

        new_record = AgentMemory(
            user_id=user_id,
            memory_type="conversation",
            key=key,
            value={"messages": messages, "timestamp": datetime.utcnow().isoformat()},
        )
        self._session.add(new_record)
        await self._session.flush()

    async def get_similar_activities(
        self, user_id: str, description: str
    ) -> list[HistoricalEntry]:
        """Find historical activities similar to the given description.

        Searches stored activity patterns for the user and returns entries
        whose description pattern appears in, or is similar to, the provided
        description. Uses simple substring/keyword matching.

        Args:
            user_id: The user's unique identifier.
            description: The activity description to match against.

        Returns:
            List of HistoricalEntry dicts ranked by relevance (frequency).
        """
        stmt = select(AgentMemory).where(
            and_(
                AgentMemory.user_id == user_id,
                AgentMemory.memory_type == "pattern",
            )
        )
        result = await self._session.execute(stmt)
        records = result.scalars().all()

        matches: list[HistoricalEntry] = []
        description_lower = description.lower()

        for record in records:
            value = record.value
            pattern = value.get("description_pattern", "")

            # Match if the pattern appears in the description or vice versa
            if pattern and (
                pattern.lower() in description_lower
                or description_lower in pattern.lower()
            ):
                matches.append(
                    HistoricalEntry(
                        description=pattern,
                        hours=value.get("typical_hours", 0.0),
                        project_name=value.get("project_name", ""),
                        frequency=value.get("frequency", 0),
                        last_used=value.get("last_used", ""),
                    )
                )

        # Sort by frequency (most common first) for relevance
        matches.sort(key=lambda x: x["frequency"], reverse=True)
        return matches
