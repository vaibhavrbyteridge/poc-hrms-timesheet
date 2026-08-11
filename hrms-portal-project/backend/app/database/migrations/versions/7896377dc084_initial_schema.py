"""initial_schema

Revision ID: 7896377dc084
Revises:
Create Date: 2026-08-04 22:13:48.157749

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7896377dc084"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all initial tables."""
    # Create enum types
    user_role = postgresql.ENUM("user", "admin", name="user_role", create_type=False)
    user_role.create(op.get_bind(), checkfirst=True)

    entry_status = postgresql.ENUM(
        "draft", "submitted", "approved", name="entry_status", create_type=False
    )
    entry_status.create(op.get_bind(), checkfirst=True)

    entry_source = postgresql.ENUM(
        "web", "teams", "ai_suggested", name="entry_source", create_type=False
    )
    entry_source.create(op.get_bind(), checkfirst=True)

    message_role = postgresql.ENUM(
        "user", "assistant", name="message_role", create_type=False
    )
    message_role.create(op.get_bind(), checkfirst=True)

    audit_action = postgresql.ENUM(
        "create", "update", "delete", name="audit_action", create_type=False
    )
    audit_action.create(op.get_bind(), checkfirst=True)

    notification_type = postgresql.ENUM(
        "reminder", "suggestion", name="notification_type", create_type=False
    )
    notification_type.create(op.get_bind(), checkfirst=True)

    notification_status = postgresql.ENUM(
        "pending",
        "delivered",
        "failed",
        "discarded",
        name="notification_status",
        create_type=False,
    )
    notification_status.create(op.get_bind(), checkfirst=True)

    # Create users table
    op.create_table(
        "users",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column("email", sa.String(254), unique=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("employee_id", sa.String(50), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(128), nullable=False),
        sa.Column(
            "role",
            user_role,
            server_default="user",
            nullable=False,
        ),
        sa.Column("manager_name", sa.String(100), nullable=True),
        sa.Column("manager_email", sa.String(254), nullable=True),
        sa.Column("timezone", sa.String(50), server_default="UTC", nullable=False),
        sa.Column("jira_account_id", sa.String(128), nullable=True),
        sa.Column("ms_graph_token_encrypted", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # Create timesheet_entries table
    op.create_table(
        "timesheet_entries",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("entry_date", sa.Date, nullable=False),
        sa.Column("jira_ref", sa.String(16), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("hours", sa.Numeric(4, 2), nullable=False),
        sa.Column(
            "status",
            entry_status,
            server_default="draft",
        ),
        sa.Column("source", entry_source, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_timesheet_entries_user_id", "timesheet_entries", ["user_id"])
    op.create_index(
        "ix_timesheet_entries_entry_date", "timesheet_entries", ["entry_date"]
    )

    # Create conversation_messages table
    op.create_table(
        "conversation_messages",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("role", message_role, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column(
            "timestamp",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_conversation_messages_user_id", "conversation_messages", ["user_id"]
    )
    op.create_index(
        "ix_conversation_messages_timestamp", "conversation_messages", ["timestamp"]
    )

    # Create audit_logs table
    op.create_table(
        "audit_logs",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "actor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("action", audit_action, nullable=False),
        sa.Column(
            "entry_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("timesheet_entries.id"),
            nullable=True,
        ),
        sa.Column("previous_values", postgresql.JSON, nullable=True),
        sa.Column("new_values", postgresql.JSON, nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])

    # Create notifications table
    op.create_table(
        "notifications",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("type", notification_type, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column(
            "status",
            notification_status,
            server_default="pending",
        ),
        sa.Column("retry_count", sa.Integer, server_default="0"),
        sa.Column("notification_date", sa.Date, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("delivered_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index(
        "ix_notifications_notification_date", "notifications", ["notification_date"]
    )

    # Create login_attempts table
    op.create_table(
        "login_attempts",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column("username", sa.String(254), nullable=False),
        sa.Column("success", sa.Boolean, nullable=False),
        sa.Column(
            "attempted_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ip_address", sa.String(45), nullable=False),
    )
    op.create_index("ix_login_attempts_username", "login_attempts", ["username"])
    op.create_index(
        "ix_login_attempts_attempted_at", "login_attempts", ["attempted_at"]
    )


def downgrade() -> None:
    """Drop all tables and enum types."""
    op.drop_table("login_attempts")
    op.drop_table("notifications")
    op.drop_table("audit_logs")
    op.drop_table("conversation_messages")
    op.drop_table("timesheet_entries")
    op.drop_table("users")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS notification_status")
    op.execute("DROP TYPE IF EXISTS notification_type")
    op.execute("DROP TYPE IF EXISTS audit_action")
    op.execute("DROP TYPE IF EXISTS message_role")
    op.execute("DROP TYPE IF EXISTS entry_source")
    op.execute("DROP TYPE IF EXISTS entry_status")
    op.execute("DROP TYPE IF EXISTS user_role")
