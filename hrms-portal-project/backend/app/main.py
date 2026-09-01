"""FastAPI application factory.

Creates and configures the FastAPI application instance with middleware,
routers, and startup/shutdown lifecycle events.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.database.engine import dispose_engine, verify_db_connection
from app.error_handlers import register_exception_handlers
from app.middleware import (
    CorsMiddleware,
    CorrelationIdMiddleware,
    InputSanitisationMiddleware,
    JwtAuthMiddleware,
    RoleCheckMiddleware,
    setup_structured_logging,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup and shutdown events.

    On startup: verifies database connectivity, clears conversation history
    (fresh chat start), starts hourly task sync scheduler.
    On shutdown: stops schedulers, disposes engine.
    """
    # Startup: verify DB connection with exponential backoff (Req 15.4, 15.5)
    await verify_db_connection()

    # Run schema migrations for new columns
    await _apply_schema_migrations()

    # Clear conversation history on boot (fresh chat start)
    # Note: todo_tasks is NOT cleared — it accumulates across reboots
    await _clear_conversations()

    # Start task sync scheduler (hourly sync for active users)
    from app.services.task_scheduler import start_task_scheduler, stop_task_scheduler

    await start_task_scheduler()

    # Start background notification scheduler (Req 11.1, 11.2)
    from app.services.notification_scheduler import (
        start_notification_scheduler,
        stop_notification_scheduler,
    )

    await start_notification_scheduler()

    yield

    # Shutdown: stop schedulers and dispose engine
    await stop_task_scheduler()
    await stop_notification_scheduler()
    await dispose_engine()


async def _apply_schema_migrations():
    """Apply any pending schema migrations (add new columns to existing tables).

    SQLAlchemy's create_all doesn't alter existing tables. This function
    handles adding new columns that were introduced after the table was first created.
    """
    import logging
    from app.database.engine import get_async_session
    from sqlalchemy import text

    logger = logging.getLogger("app.startup")

    # Add-column migrations: (table, column, ADD COLUMN sql)
    add_column_migrations = [
        ("todo_tasks", "hours_worked_total", "ALTER TABLE todo_tasks ADD COLUMN hours_worked_total FLOAT DEFAULT 0.0"),
    ]

    # Column-alter migrations run unconditionally but are idempotent for MySQL.
    # Make timesheet_entries.jira_ref nullable + widen to VARCHAR(20) so work
    # without a Jira ticket (standups, KPI, manual docs) can be logged.
    alter_migrations = [
        ("timesheet_entries.jira_ref -> VARCHAR(20) NULL",
         "ALTER TABLE timesheet_entries MODIFY COLUMN jira_ref VARCHAR(20) NULL"),
    ]

    def _is_mysql(url: str) -> bool:
        return "mysql" in (url or "").lower()

    try:
        from app.config import get_settings
        is_mysql = _is_mysql(get_settings().database_url)
    except Exception:
        is_mysql = False

    try:
        async with get_async_session() as session:
            # Column existence check differs by dialect.
            for table, column, sql in add_column_migrations:
                try:
                    if is_mysql:
                        result = await session.execute(
                            text(
                                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t"
                            ),
                            {"t": table},
                        )
                        columns = [row[0] for row in result.fetchall()]
                    else:
                        result = await session.execute(text(f"PRAGMA table_info({table})"))
                        columns = [row[1] for row in result.fetchall()]
                    if column not in columns:
                        await session.execute(text(sql))
                        logger.info("Migration: added column '%s' to '%s'", column, table)
                except Exception as e:
                    logger.debug("Migration check for %s.%s: %s", table, column, e)

            # MODIFY COLUMN is MySQL-specific; SQLite is nullable-flexible already.
            if is_mysql:
                for label, sql in alter_migrations:
                    try:
                        await session.execute(text(sql))
                        logger.info("Migration applied: %s", label)
                    except Exception as e:
                        logger.debug("Alter migration skipped (%s): %s", label, e)
    except Exception as e:
        logger.warning("Schema migration failed: %s", e)


async def _clear_conversations():
    """Clear conversation messages on boot for fresh chat context.

    Note: todo_tasks table is NOT cleared — it persists across reboots.
    Only chat history is reset so the bot starts fresh conversationally.
    """
    import logging
    from app.database.engine import get_async_session
    from sqlalchemy import text

    logger = logging.getLogger("app.startup")

    try:
        async with get_async_session() as session:
            await session.execute(text("DELETE FROM conversation_messages"))
            logger.info("Cleared conversation_messages table on boot")

            try:
                await session.execute(text("DELETE FROM bot_messages"))
            except Exception:
                pass

            try:
                await session.execute(text("DELETE FROM bot_sessions"))
            except Exception:
                pass

        logger.info("Chat state cleared — fresh start (todo_tasks preserved)")
    except Exception as e:
        logger.warning(f"Could not clear chat state on startup: {e}")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Validates all required environment variables at startup (Req 15.3).
    If any required variable is missing, the application will fail to start
    with a clear error message indicating the missing variable.

    Middleware pipeline order (Req 16.3, 16.4, 18.1, 18.3, 18.6):
    Request → CORS → Correlation ID → Rate Limiter → Input Sanitiser → JWT Auth → Role Check → Route Handler

    Note: Starlette processes middleware in reverse order of add_middleware calls.
    The LAST middleware added is the FIRST to process the request.
    """
    # Validate settings at startup - fails immediately if env vars are missing
    settings = get_settings()

    # Set up structured JSON logging
    setup_structured_logging()

    app = FastAPI(
        title=settings.app_name,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url="/api/redoc",
        lifespan=lifespan,
    )

    # =========================================================================
    # Middleware Pipeline
    # =========================================================================
    # Starlette processes middleware in reverse order of registration.
    # We add them in reverse pipeline order so the request flows:
    # CORS → Correlation ID → Rate Limiter → Sanitiser → JWT Auth → Role Check
    # =========================================================================

    # 6. Role Check (last in pipeline, first registered)
    app.add_middleware(RoleCheckMiddleware)

    # 5. JWT Authentication
    app.add_middleware(
        JwtAuthMiddleware,
        jwt_secret_key=settings.jwt_secret_key,
        jwt_algorithm=settings.jwt_algorithm,
    )

    # 4. Input Sanitisation (script tags, SQL injection → 422)
    app.add_middleware(InputSanitisationMiddleware)

    # 3. Correlation ID & Structured Logging
    app.add_middleware(CorrelationIdMiddleware)

    # 1. CORS (first to process, last registered)
    app.add_middleware(CorsMiddleware, allowed_origins=settings.allowed_origins_list)

    # =========================================================================
    # Exception Handlers (Req 16.3, 16.4, 16.5)
    # =========================================================================
    register_exception_handlers(app)

    # =========================================================================
    # Routers
    # =========================================================================
    from app.routers.auth import router as auth_router
    from app.routers.audit import router as audit_router
    from app.routers.calendar import router as calendar_router
    from app.routers.chat import router as chat_router
    from app.routers.health import router as health_router
    from app.routers.jira import router as jira_router
    from app.routers.kpi import router as kpi_router
    from app.routers.microsoft import router as microsoft_router
    from app.routers.performance import router as performance_router
    from app.routers.sync import router as sync_router
    from app.routers.teams_webhook import router as teams_webhook_router
    from app.routers.timesheets import router as timesheets_router
    from app.routers.users import router as users_router

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(audit_router)
    app.include_router(calendar_router)
    app.include_router(chat_router)
    app.include_router(jira_router)
    app.include_router(kpi_router)
    app.include_router(microsoft_router)
    app.include_router(performance_router)
    app.include_router(sync_router)
    app.include_router(teams_webhook_router)
    app.include_router(timesheets_router)
    app.include_router(users_router)

    return app


app = create_app()
