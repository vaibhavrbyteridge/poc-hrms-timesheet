"""Pydantic request/response schemas package.

Import all schemas here for convenient access.
"""

from app.schemas.audit import AuditFilter
from app.schemas.auth import LoginRequest, LogoutResponse, TokenResponse
from app.schemas.chat import ChatMessage, ChatResponse
from app.schemas.common import ErrorResponse, FieldError, PaginatedResult
from app.schemas.teams_integration import (
    BotFrameworkActivity,
    BotFrameworkActivityResponse,
    BotFrameworkConversation,
    BotFrameworkFrom,
    ProactiveMessage,
)
from app.schemas.timesheet import (
    TimesheetCreate,
    TimesheetFilter,
    TimesheetResponse,
    TimesheetUpdate,
)
from app.schemas.user import UserListResponse, UserProfile

__all__ = [
    # Auth
    "LoginRequest",
    "TokenResponse",
    "LogoutResponse",
    # Timesheet
    "TimesheetCreate",
    "TimesheetUpdate",
    "TimesheetFilter",
    "TimesheetResponse",
    # Chat
    "ChatMessage",
    "ChatResponse",
    # Audit
    "AuditFilter",
    # User
    "UserProfile",
    "UserListResponse",
    # Common
    "PaginatedResult",
    "ErrorResponse",
    "FieldError",
    # Teams Integration
    "BotFrameworkFrom",
    "BotFrameworkConversation",
    "BotFrameworkActivity",
    "BotFrameworkActivityResponse",
    "ProactiveMessage",
]
