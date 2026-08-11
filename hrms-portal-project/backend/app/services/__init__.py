"""Services package for the AI Timesheet Compliance Assistant.

Import service classes here for convenient access.
"""

from app.services.audit_service import (
    AuditImmutabilityError,
    AuditService,
)
from app.services.auth_service import (
    AccountLockedError,
    AuthenticationError,
    AuthService,
    InvalidCredentialsError,
    InvalidTokenError,
)
from app.services.calendar_service import (
    CalendarApiError,
    CalendarDateRangeError,
    CalendarEvent,
    CalendarOAuthError,
    CalendarService,
)
from app.services.chat_service import ChatService
from app.services.jira_service import (
    JiraApiError,
    JiraRateLimitError,
    JiraService,
    JiraTicket,
)
from app.services.notification_service import (
    NotificationDeliveryError,
    NotificationService,
)
from app.services.timesheet_service import (
    ApprovedEntryError,
    EntryNotFoundError,
    OwnershipError,
    TimesheetService,
)
from app.services.user_service import UserService

__all__ = [
    "AuditService",
    "AuditImmutabilityError",
    "AuthService",
    "AuthenticationError",
    "InvalidCredentialsError",
    "AccountLockedError",
    "InvalidTokenError",
    "CalendarService",
    "CalendarEvent",
    "CalendarApiError",
    "CalendarOAuthError",
    "CalendarDateRangeError",
    "ChatService",
    "JiraService",
    "JiraTicket",
    "JiraApiError",
    "JiraRateLimitError",
    "NotificationService",
    "NotificationDeliveryError",
    "TimesheetService",
    "OwnershipError",
    "ApprovedEntryError",
    "EntryNotFoundError",
    "UserService",
]
