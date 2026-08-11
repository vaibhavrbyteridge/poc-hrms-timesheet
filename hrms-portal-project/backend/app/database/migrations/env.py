"""Alembic migrations environment configuration.

Configured for async SQLAlchemy with PostgreSQL. Reads the database URL
from the application settings (environment variables).
"""

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import the Base directly (not via __init__ to avoid triggering engine creation)
from app.database.base import Base  # noqa: E402

# Import all models so they are registered with Base.metadata
from app.models.user import User  # noqa: E402, F401
from app.models.timesheet import TimesheetEntry  # noqa: E402, F401
from app.models.conversation import ConversationMessage  # noqa: E402, F401
from app.models.audit_log import AuditLog  # noqa: E402, F401
from app.models.notification import Notification  # noqa: E402, F401
from app.models.login_attempt import LoginAttempt  # noqa: E402, F401
from app.models.bot_conversation import BotConversation  # noqa: E402, F401
from app.models.bot_message import BotMessage  # noqa: E402, F401
from app.models.bot_notification import BotNotification  # noqa: E402, F401
from app.models.bot_user import BotUser  # noqa: E402, F401
from app.models.bot_session import BotSession  # noqa: E402, F401

target_metadata = Base.metadata

# Override sqlalchemy.url from environment if DATABASE_URL is set
database_url = os.environ.get("DATABASE_URL")
if database_url:
    config.set_main_option("sqlalchemy.url", database_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine,
    though an Engine is acceptable here as well. By skipping the Engine
    creation we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations within a connection context."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode using async engine.

    Creates an async Engine and associates a connection with the context.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
