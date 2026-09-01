"""SQLAlchemy ORM models package.

Import all models here to ensure they are registered with the declarative base
and available for Alembic migrations auto-detection.
"""

from app.models.audit_log import AuditLog
from app.models.bot_conversation import BotConversation
from app.models.bot_message import BotMessage
from app.models.bot_notification import BotNotification
from app.models.bot_session import BotSession
from app.models.bot_user import BotUser
from app.models.conversation import ConversationMessage
from app.models.kpi import KPIQuarter, KPIDefinition, KPICompletion
from app.models.login_attempt import LoginAttempt
from app.models.notification import Notification
from app.models.timesheet import TimesheetEntry
from app.models.todo_task import ToDoTask
from app.models.completed_task import CompletedTask
from app.models.outlook_email import OutlookEmail
from app.models.sync_run import SyncRun
from app.models.user import User

__all__ = [
    "User",
    "TimesheetEntry",
    "ToDoTask",
    "CompletedTask",
    "OutlookEmail",
    "SyncRun",
    "ConversationMessage",
    "AuditLog",
    "Notification",
    "LoginAttempt",
    "BotConversation",
    "BotMessage",
    "BotNotification",
    "BotSession",
    "BotUser",
    "KPIQuarter",
    "KPIDefinition",
    "KPICompletion",
]
