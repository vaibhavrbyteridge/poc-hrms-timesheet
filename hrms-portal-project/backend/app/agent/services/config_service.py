"""Configuration service for the Autonomous Timesheet Management Agent.

Centralizes access to tunable parameters (story-point mapping, daily hours, Jira project key)
with environment variable support, documented defaults, and hot-reload capability.

Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5
"""

import json
import logging
import os

from app.agent.models import DEFAULT_STORY_POINT_MAPPING

logger = logging.getLogger(__name__)

# Default configuration values
DEFAULT_REQUIRED_DAILY_HOURS: float = 8.0
DEFAULT_JIRA_PROJECT_KEY: str = "PROJ"


class AgentConfigService:
    """Centralized configuration service for the autonomous timesheet agent.

    Reads tunable parameters from environment variables at initialization,
    falling back to documented defaults when variables are not set. Logs
    warnings when defaults are used.

    Supports hot-reload via the reload() method, allowing configuration
    updates without application restart (Requirement 11.5).
    """

    def __init__(self) -> None:
        """Initialize the configuration service by loading values from environment."""
        self._story_point_mapping: dict[float, float] = {}
        self._required_daily_hours: float = DEFAULT_REQUIRED_DAILY_HOURS
        self._jira_project_key: str = DEFAULT_JIRA_PROJECT_KEY
        self._load_config()

    def _load_config(self) -> None:
        """Load all configuration values from environment variables with fallback to defaults."""
        self._load_story_point_mapping()
        self._load_required_daily_hours()
        self._load_jira_project_key()

    def _load_story_point_mapping(self) -> None:
        """Load story-point mapping from STORY_POINT_MAPPING environment variable.

        Expected format: JSON string, e.g. '{"0.5": 1.0, "1.0": 2.0, ...}'
        Falls back to DEFAULT_STORY_POINT_MAPPING if not set or invalid.
        """
        env_value = os.environ.get("STORY_POINT_MAPPING")

        if env_value is None:
            logger.warning(
                "STORY_POINT_MAPPING not set in environment variables. "
                "Using default story-point mapping: %s",
                DEFAULT_STORY_POINT_MAPPING,
            )
            self._story_point_mapping = DEFAULT_STORY_POINT_MAPPING.copy()
            return

        try:
            parsed = json.loads(env_value)
            if not isinstance(parsed, dict):
                raise ValueError("STORY_POINT_MAPPING must be a JSON object")
            # Convert string keys to floats
            self._story_point_mapping = {
                float(k): float(v) for k, v in parsed.items()
            }
            logger.info(
                "Loaded STORY_POINT_MAPPING from environment: %s",
                self._story_point_mapping,
            )
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            logger.warning(
                "Invalid STORY_POINT_MAPPING value in environment ('%s'): %s. "
                "Using default story-point mapping.",
                env_value,
                e,
            )
            self._story_point_mapping = DEFAULT_STORY_POINT_MAPPING.copy()

    def _load_required_daily_hours(self) -> None:
        """Load required daily hours from REQUIRED_DAILY_HOURS environment variable.

        Expected format: float as string, e.g. "8.0"
        Falls back to DEFAULT_REQUIRED_DAILY_HOURS (8.0) if not set or invalid.
        """
        env_value = os.environ.get("REQUIRED_DAILY_HOURS")

        if env_value is None:
            logger.warning(
                "REQUIRED_DAILY_HOURS not set in environment variables. "
                "Using default value: %s",
                DEFAULT_REQUIRED_DAILY_HOURS,
            )
            self._required_daily_hours = DEFAULT_REQUIRED_DAILY_HOURS
            return

        try:
            parsed = float(env_value)
            if parsed <= 0:
                raise ValueError("REQUIRED_DAILY_HOURS must be a positive number")
            self._required_daily_hours = parsed
            logger.info(
                "Loaded REQUIRED_DAILY_HOURS from environment: %s",
                self._required_daily_hours,
            )
        except (ValueError, TypeError) as e:
            logger.warning(
                "Invalid REQUIRED_DAILY_HOURS value in environment ('%s'): %s. "
                "Using default value: %s",
                env_value,
                e,
                DEFAULT_REQUIRED_DAILY_HOURS,
            )
            self._required_daily_hours = DEFAULT_REQUIRED_DAILY_HOURS

    def _load_jira_project_key(self) -> None:
        """Load Jira project key from JIRA_PROJECT_KEY environment variable.

        Expected format: string, e.g. "PROJ"
        Falls back to DEFAULT_JIRA_PROJECT_KEY ("PROJ") if not set or empty.
        """
        env_value = os.environ.get("JIRA_PROJECT_KEY")

        if env_value is None or env_value.strip() == "":
            logger.warning(
                "JIRA_PROJECT_KEY not set in environment variables. "
                "Using default value: '%s'",
                DEFAULT_JIRA_PROJECT_KEY,
            )
            self._jira_project_key = DEFAULT_JIRA_PROJECT_KEY
            return

        self._jira_project_key = env_value.strip()
        logger.info(
            "Loaded JIRA_PROJECT_KEY from environment: '%s'",
            self._jira_project_key,
        )

    def get_story_point_mapping(self) -> dict[float, float]:
        """Return the configured story-point to hours mapping.

        Returns:
            Dictionary mapping story points (float) to estimated hours (float).
        """
        return self._story_point_mapping.copy()

    def get_required_daily_hours(self) -> float:
        """Return the configured required daily working hours target.

        Returns:
            The number of hours required per day (default: 8.0).
        """
        return self._required_daily_hours

    def get_jira_project_key(self) -> str:
        """Return the configured Jira project key.

        Returns:
            The Jira project key string (default: "PROJ").
        """
        return self._jira_project_key

    def reload(self) -> None:
        """Reload all configuration values from environment variables.

        Supports hot-reload without application restart (Requirement 11.5).
        Re-reads all environment variables and updates internal state.
        """
        logger.info("Reloading agent configuration from environment variables...")
        self._load_config()
        logger.info("Agent configuration reloaded successfully.")
