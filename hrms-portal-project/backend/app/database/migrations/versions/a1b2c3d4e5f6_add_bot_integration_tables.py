"""add bot integration tables

Revision ID: a1b2c3d4e5f6
Revises: 7896377dc084
Create Date: 2026-08-05 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "7896377dc084"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create bot integration tables."""
    # Create enum types for bot tables
    bot_conv_status = postgresql.ENUM(
        "active", "archived", "closed", name="bot_conv_status", create_type=False
    )
    bot_conv_status.create(op.get_bind(), checkfirst=True)

    bot_sender_type = postgresql.ENUM(
        "user", "bot", name="bot_sender_type", create_type=False
    )
    bot_sender_type.create(op.get_bind(), checkfirst=True)

    bot_msg_format = postgresql.ENUM(
        "text", "adaptive_card", "suggestion", name="bot_msg_format", create_type=False
    )
    bot_msg_format.create(op.get_bind(), checkfirst=True)

    bot_notif_type = postgresql.ENUM(
        "reminder", "alert", "follow_up", name="bot_notif_type", create_type=False
    )
    bot_notif_type.create(op.get_bind(), checkfirst=True)

    bot_notif_status = postgresql.ENUM(
        "pending", "delivered", "failed", name="bot_notif_status", create_type=False
    )
    bot_notif_status.create(op.get_bind(), checkfirst=True)

    # Create bot_users table
    op.create_table(
        "bot_users",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "teams_user_id", sa.String(100), unique=True, nullable=False
        ),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=True,
        ),
        sa.Column(
            "last_active_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_bot_users_teams_user_id", "bot_users", ["teams_user_id"])
    op.create_index("ix_bot_users_email", "bot_users", ["email"])

    # Create bot_conversations table
    op.create_table(
        "bot_conversations",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "conversation_id", sa.String(100), unique=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_activity_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "status",
            bot_conv_status,
            server_default="active",
        ),
    )
    op.create_index(
        "ix_bot_conversations_conversation_id",
        "bot_conversations",
        ["conversation_id"],
    )

    # Create bot_messages table
    op.create_table(
        "bot_messages",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "conversation_id",
            sa.String(100),
            sa.ForeignKey("bot_conversations.conversation_id"),
            nullable=False,
        ),
        sa.Column("sender_type", bot_sender_type, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column(
            "message_format",
            bot_msg_format,
            server_default="text",
        ),
        sa.Column(
            "timestamp",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_bot_messages_conversation_id", "bot_messages", ["conversation_id"]
    )
    op.create_index("ix_bot_messages_timestamp", "bot_messages", ["timestamp"])

    # Create bot_notifications table
    op.create_table(
        "bot_notifications",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("notification_type", bot_notif_type, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column(
            "status",
            bot_notif_status,
            server_default="pending",
        ),
        sa.Column("retry_count", sa.Integer, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("delivered_at", sa.DateTime, nullable=True),
    )
    op.create_index(
        "ix_bot_notifications_user_id", "bot_notifications", ["user_id"]
    )

    # Create bot_sessions table
    op.create_table(
        "bot_sessions",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.String(100),
            sa.ForeignKey("bot_conversations.conversation_id"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime,
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime, nullable=True),
        sa.Column("session_state", sa.Text, nullable=True),
    )


def downgrade() -> None:
    """Drop bot integration tables and enum types."""
    op.drop_table("bot_sessions")
    op.drop_table("bot_notifications")
    op.drop_table("bot_messages")
    op.drop_table("bot_conversations")
    op.drop_table("bot_users")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS bot_notif_status")
    op.execute("DROP TYPE IF EXISTS bot_notif_type")
    op.execute("DROP TYPE IF EXISTS bot_msg_format")
    op.execute("DROP TYPE IF EXISTS bot_sender_type")
    op.execute("DROP TYPE IF EXISTS bot_conv_status")
