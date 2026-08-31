"""Pending action management for write operation confirmation.

This module implements the confirmation mechanism required for write operations.
The LLM prepares actions, they are stored as pending, and only executed
after explicit user confirmation.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

logger = logging.getLogger("app.agent.strands.confirmation")

# Pending actions expire after 5 minutes of inactivity
PENDING_ACTION_TTL_MINUTES = 5


class ActionType(str, Enum):
    """Types of write operations that require confirmation."""
    CREATE_TASK = "create_task"
    COMPLETE_TASK = "complete_task"
    UPDATE_HOURS = "update_hours"
    LOG_TO_TIMESHEET = "log_to_timesheet"
    LOG_SPECIFIC_TO_TIMESHEET = "log_specific_to_timesheet"
    DELETE_FROM_TIMESHEET = "delete_from_timesheet"
    DELETE_ALL_FROM_TIMESHEET = "delete_all_from_timesheet"
    REFRESH_TASKS = "refresh_tasks"


@dataclass
class PendingAction:
    """A write operation awaiting user confirmation.
    
    Attributes:
        action_type: The type of write operation
        payload: The data needed to execute the action
        description: Human-readable description of what will happen
        created_at: When this pending action was created
        expires_at: When this pending action expires
    """
    action_type: ActionType
    payload: Dict[str, Any]
    description: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(minutes=PENDING_ACTION_TTL_MINUTES))
    
    def is_expired(self) -> bool:
        """Check if this pending action has expired."""
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self) -> dict:
        """Serialize to dictionary for storage."""
        return {
            "action_type": self.action_type.value,
            "payload": self.payload,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "PendingAction":
        """Deserialize from dictionary."""
        return cls(
            action_type=ActionType(data["action_type"]),
            payload=data["payload"],
            description=data["description"],
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
        )


class PendingActionStore:
    """In-memory store for pending actions per user.
    
    In a production environment, this could be backed by Redis or the database
    for persistence across restarts and horizontal scaling.
    """
    
    def __init__(self):
        # Map of user_id -> list of PendingAction
        self._store: Dict[str, List[PendingAction]] = {}
    
    def add_pending_action(self, user_id: UUID, action: PendingAction) -> None:
        """Add a pending action for a user.
        
        Clears any expired actions first and limits to most recent action.
        """
        user_key = str(user_id)
        
        # Clear expired actions
        self._cleanup_expired(user_key)
        
        # Store the new pending action (replacing any existing)
        self._store[user_key] = [action]
        
        logger.info(
            "Added pending action for user=%s: %s",
            user_id, action.action_type.value
        )
    
    def get_pending_action(self, user_id: UUID) -> Optional[PendingAction]:
        """Get the most recent pending action for a user.
        
        Returns None if no pending action or if it has expired.
        """
        user_key = str(user_id)
        self._cleanup_expired(user_key)
        
        actions = self._store.get(user_key, [])
        if actions:
            return actions[-1]  # Most recent
        return None
    
    def has_pending_action(self, user_id: UUID) -> bool:
        """Check if a user has any pending actions."""
        return self.get_pending_action(user_id) is not None
    
    def clear_pending_actions(self, user_id: UUID) -> None:
        """Clear all pending actions for a user (after confirmation or rejection)."""
        user_key = str(user_id)
        if user_key in self._store:
            del self._store[user_key]
            logger.info("Cleared pending actions for user=%s", user_id)
    
    def _cleanup_expired(self, user_key: str) -> None:
        """Remove expired actions for a user."""
        if user_key in self._store:
            self._store[user_key] = [
                a for a in self._store[user_key] if not a.is_expired()
            ]
            if not self._store[user_key]:
                del self._store[user_key]


# Global singleton store
_pending_store = PendingActionStore()


def get_pending_store() -> PendingActionStore:
    """Get the global pending action store."""
    return _pending_store


def is_confirmation_message(message: str) -> bool:
    """Check if a message is a confirmation of a pending action.
    
    Returns True for messages like:
    - "yes", "confirm", "go ahead", "do it", "proceed", "ok", "sure"
    
    Returns False for messages like:
    - "no", "cancel", "wait", "stop", "don't", "nevermind"
    """
    message_lower = message.strip().lower()
    
    # Positive confirmations
    confirmations = {
        "yes", "y", "confirm", "confirmed", "go ahead", "go", "do it", 
        "proceed", "ok", "okay", "sure", "yep", "yup", "yeah", "affirmative",
        "approve", "approved", "accept", "yes please", "please do",
        "yes, confirm", "yes confirm", "yes, please", "that's correct",
        "correct", "right", "exactly", "perfect", "looks good", "lgtm"
    }
    
    # Check exact match first
    if message_lower in confirmations:
        return True
    
    # Check if message starts with confirmation
    for conf in confirmations:
        if message_lower.startswith(conf):
            return True
    
    return False


def is_rejection_message(message: str) -> bool:
    """Check if a message is a rejection of a pending action.
    
    Returns True for messages like:
    - "no", "cancel", "wait", "stop", "don't"
    """
    message_lower = message.strip().lower()
    
    rejections = {
        "no", "n", "cancel", "cancelled", "stop", "wait", "don't", "dont",
        "nevermind", "never mind", "nope", "nah", "negative", "abort",
        "reject", "rejected", "no thanks", "not now", "hold on", "hold"
    }
    
    # Check exact match first
    if message_lower in rejections:
        return True
    
    # Check if message starts with rejection
    for rej in rejections:
        if message_lower.startswith(rej):
            return True
    
    return False
