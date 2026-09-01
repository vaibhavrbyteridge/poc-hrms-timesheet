"""Async SQLAlchemy engine, session factory, and connection management.

Supports MySQL (via aiomysql) and SQLite (via aiosqlite) as backends.
The active database is determined by the DATABASE_URL environment variable.

Implements:
- Async engine using create_async_engine
- Session factory using async_sessionmaker
- Table creation and initialization on startup
- Context manager for sessions (used by scheduler and other non-request contexts)
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

logger = logging.getLogger(__name__)

import threading

_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None
_thread_local = threading.local()


def _is_sqlite(db_url: str) -> bool:
    """Check if the database URL is for SQLite."""
    return "sqlite" in db_url


def _create_engine() -> AsyncEngine:
    """Create a new async engine instance with proper configuration."""
    settings = get_settings()
    db_url = settings.database_url

    connect_args = {}
    pool_kwargs = {
        "pool_pre_ping": True,
    }

    if _is_sqlite(db_url):
        db_path = db_url.split("///")[-1] if "///" in db_url else ""
        if db_path and db_path != ":memory:":
            os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 30
    else:
        pool_kwargs["pool_size"] = 5
        pool_kwargs["max_overflow"] = 10
        pool_kwargs["pool_recycle"] = 1800

    engine = create_async_engine(
        db_url,
        echo=False,
        connect_args=connect_args,
        **pool_kwargs,
    )

    if _is_sqlite(db_url):
        @event.listens_for(engine.sync_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return engine


def get_engine() -> AsyncEngine:
    """Get or create the async SQLAlchemy engine.

    Returns a thread-local engine when called from a non-main thread
    (e.g., the Strands agent thread) to avoid aiomysql event loop conflicts.
    The main thread uses a shared global engine.
    """
    global _engine

    # Check if we're in a non-main thread (agent thread)
    if threading.current_thread() is not threading.main_thread():
        # Use thread-local engine to avoid event loop conflicts with aiomysql
        engine = getattr(_thread_local, 'engine', None)
        if engine is None:
            engine = _create_engine()
            _thread_local.engine = engine
        return engine

    # Main thread — use the global singleton
    if _engine is None:
        settings = get_settings()
        _engine = _create_engine()
        # Only enable echo on the main engine if debug
        if settings.debug:
            _engine = _create_engine()
            # Re-create with echo
            db_url = settings.database_url
            connect_args = {}
            pool_kwargs = {"pool_pre_ping": True}
            if _is_sqlite(db_url):
                connect_args["check_same_thread"] = False
                connect_args["timeout"] = 30
            else:
                pool_kwargs["pool_size"] = 5
                pool_kwargs["max_overflow"] = 10
                pool_kwargs["pool_recycle"] = 1800
            _engine = create_async_engine(
                db_url,
                echo=True,
                connect_args=connect_args,
                **pool_kwargs,
            )
            if _is_sqlite(db_url):
                @event.listens_for(_engine.sync_engine, "connect")
                def set_sqlite_pragma(dbapi_connection, connection_record):
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA journal_mode=WAL")
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.execute("PRAGMA busy_timeout=30000")
                    cursor.execute("PRAGMA synchronous=NORMAL")
                    cursor.close()

    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get or create the async session factory.
    
    Returns a thread-local session factory when called from non-main threads.
    """
    global _async_session_factory

    if threading.current_thread() is not threading.main_thread():
        factory = getattr(_thread_local, 'session_factory', None)
        if factory is None:
            factory = async_sessionmaker(
                get_engine(),
                class_=AsyncSession,
                expire_on_commit=False,
            )
            _thread_local.session_factory = factory
        return factory

    if _async_session_factory is None:
        _async_session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _async_session_factory


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session.

    Usage as a FastAPI dependency:
        async def my_route(db: AsyncSession = Depends(get_db_session)):
            ...
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_async_session():
    """Context manager for getting a session outside of request context.

    Used by background schedulers and other non-FastAPI contexts.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def verify_db_connection() -> None:
    """Verify database connectivity and create tables if needed.

    For SQLite, this creates all tables on first run.
    Retries with exponential backoff on failure (1s, 2s, 4s, 8s, 16s).
    Terminates process after 5 failed attempts.
    """
    max_attempts = 5
    base_delay = 1
    engine = get_engine()

    for attempt in range(1, max_attempts + 1):
        try:
            # Create all tables (SQLite will create the file if needed)
            from app.database.base import Base
            # Import all models so they register with Base.metadata
            import app.models.user  # noqa: F401
            import app.models.timesheet  # noqa: F401
            import app.models.conversation  # noqa: F401
            import app.models.audit_log  # noqa: F401
            import app.models.notification  # noqa: F401
            import app.models.login_attempt  # noqa: F401
            import app.models.todo_task  # noqa: F401
            import app.models.completed_task  # noqa: F401
            import app.models.kpi  # noqa: F401
            import app.models.outlook_email  # noqa: F401
            import app.models.sync_run  # noqa: F401

            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            # Verify connection works
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))

            logger.info("Database connection established successfully.")
            return
        except Exception as exc:
            delay = base_delay * (2 ** (attempt - 1))
            if attempt < max_attempts:
                logger.warning(
                    "Database connection attempt %d/%d failed: %s. "
                    "Retrying in %d seconds...",
                    attempt,
                    max_attempts,
                    str(exc),
                    delay,
                )
                await asyncio.sleep(delay)
            else:
                logger.error(
                    "Database connection failed after %d attempts. "
                    "Last error: %s. Terminating process.",
                    max_attempts,
                    str(exc),
                )
                sys.exit(1)


async def dispose_engine() -> None:
    """Dispose of the async engine and close all connections."""
    global _engine, _async_session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _async_session_factory = None
