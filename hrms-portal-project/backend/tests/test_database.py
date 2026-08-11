"""Tests for database models and engine configuration."""

import uuid
from datetime import date, datetime
from unittest.mock import AsyncMock, patch

import pytest

from app.database.base import Base
from app.models import (
    AuditLog,
    ConversationMessage,
    LoginAttempt,
    Notification,
    TimesheetEntry,
    User,
)


class TestModelsRegistration:
    """Tests that all models are properly registered with the declarative base."""

    def test_all_tables_registered(self):
        """All 6 tables should be registered with Base.metadata."""
        expected_tables = {
            "users",
            "timesheet_entries",
            "conversation_messages",
            "audit_logs",
            "notifications",
            "login_attempts",
        }
        assert set(Base.metadata.tables.keys()) == expected_tables

    def test_user_table_columns(self):
        """User model should have all expected columns."""
        table = Base.metadata.tables["users"]
        expected_columns = {
            "id",
            "email",
            "name",
            "employee_id",
            "password_hash",
            "role",
            "manager_name",
            "manager_email",
            "timezone",
            "jira_account_id",
            "ms_graph_token_encrypted",
            "created_at",
            "updated_at",
        }
        assert set(table.columns.keys()) == expected_columns

    def test_timesheet_entry_table_columns(self):
        """TimesheetEntry model should have all expected columns."""
        table = Base.metadata.tables["timesheet_entries"]
        expected_columns = {
            "id",
            "user_id",
            "entry_date",
            "jira_ref",
            "description",
            "hours",
            "status",
            "source",
            "created_at",
            "updated_at",
        }
        assert set(table.columns.keys()) == expected_columns

    def test_conversation_message_table_columns(self):
        """ConversationMessage model should have all expected columns."""
        table = Base.metadata.tables["conversation_messages"]
        expected_columns = {"id", "user_id", "role", "content", "timestamp"}
        assert set(table.columns.keys()) == expected_columns

    def test_audit_log_table_columns(self):
        """AuditLog model should have all expected columns."""
        table = Base.metadata.tables["audit_logs"]
        expected_columns = {
            "id",
            "actor_id",
            "action",
            "entry_id",
            "previous_values",
            "new_values",
            "timestamp",
        }
        assert set(table.columns.keys()) == expected_columns

    def test_notification_table_columns(self):
        """Notification model should have all expected columns."""
        table = Base.metadata.tables["notifications"]
        expected_columns = {
            "id",
            "user_id",
            "type",
            "content",
            "status",
            "retry_count",
            "notification_date",
            "created_at",
            "delivered_at",
        }
        assert set(table.columns.keys()) == expected_columns

    def test_login_attempt_table_columns(self):
        """LoginAttempt model should have all expected columns."""
        table = Base.metadata.tables["login_attempts"]
        expected_columns = {"id", "username", "success", "attempted_at", "ip_address"}
        assert set(table.columns.keys()) == expected_columns


class TestModelConstraints:
    """Tests for model constraints and indexes."""

    def test_user_email_unique(self):
        """User email column should be unique."""
        table = Base.metadata.tables["users"]
        email_col = table.columns["email"]
        assert email_col.unique is True

    def test_user_email_not_nullable(self):
        """User email column should not be nullable."""
        table = Base.metadata.tables["users"]
        email_col = table.columns["email"]
        assert email_col.nullable is False

    def test_user_employee_id_unique(self):
        """User employee_id column should be unique."""
        table = Base.metadata.tables["users"]
        col = table.columns["employee_id"]
        assert col.unique is True

    def test_timesheet_hours_precision(self):
        """TimesheetEntry hours column should have precision (4, 2)."""
        table = Base.metadata.tables["timesheet_entries"]
        hours_col = table.columns["hours"]
        assert hours_col.type.precision == 4
        assert hours_col.type.scale == 2

    def test_timesheet_user_id_foreign_key(self):
        """TimesheetEntry user_id should reference users.id."""
        table = Base.metadata.tables["timesheet_entries"]
        user_id_col = table.columns["user_id"]
        fk = list(user_id_col.foreign_keys)[0]
        assert str(fk.column) == "users.id"

    def test_audit_log_entry_id_nullable(self):
        """AuditLog entry_id should be nullable."""
        table = Base.metadata.tables["audit_logs"]
        entry_id_col = table.columns["entry_id"]
        assert entry_id_col.nullable is True

    def test_notification_retry_count_default(self):
        """Notification retry_count should default to 0."""
        table = Base.metadata.tables["notifications"]
        col = table.columns["retry_count"]
        assert col.default.arg == 0


class TestExponentialBackoff:
    """Tests for the database connection exponential backoff logic."""

    @pytest.mark.asyncio
    async def test_successful_connection_first_attempt(self):
        """Should connect successfully on first attempt without delays."""
        from unittest.mock import MagicMock

        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()

        # Create a proper async context manager for engine.connect()
        class MockAsyncContextManager:
            async def __aenter__(self):
                return mock_conn

            async def __aexit__(self, *args):
                return False

        mock_engine = MagicMock()
        mock_engine.connect.return_value = MockAsyncContextManager()

        from app.database.engine import verify_db_connection

        with patch("app.database.engine.get_engine", return_value=mock_engine):
            # This should not raise or call sys.exit
            await verify_db_connection()

    @pytest.mark.asyncio
    async def test_terminates_after_5_failures(self):
        """Should terminate process after 5 failed connection attempts."""
        with patch("app.database.engine.get_engine") as mock_get_engine:
            mock_engine = AsyncMock()
            mock_engine.connect.return_value.__aenter__ = AsyncMock(
                side_effect=ConnectionError("Connection refused")
            )
            mock_engine.connect.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_get_engine.return_value = mock_engine

            with patch("app.database.engine.asyncio.sleep") as mock_sleep:
                with patch("sys.exit") as mock_exit:
                    from app.database.engine import verify_db_connection

                    with patch(
                        "app.database.engine.get_engine", return_value=mock_engine
                    ):
                        await verify_db_connection()

                    mock_exit.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_exponential_backoff_delays(self):
        """Should use exponential backoff delays: 1s, 2s, 4s, 8s between attempts."""
        with patch("app.database.engine.get_engine") as mock_get_engine:
            mock_engine = AsyncMock()
            mock_engine.connect.return_value.__aenter__ = AsyncMock(
                side_effect=ConnectionError("Connection refused")
            )
            mock_engine.connect.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_get_engine.return_value = mock_engine

            with patch("app.database.engine.asyncio.sleep") as mock_sleep:
                with patch("sys.exit"):
                    from app.database.engine import verify_db_connection

                    with patch(
                        "app.database.engine.get_engine", return_value=mock_engine
                    ):
                        await verify_db_connection()

                    # Should have slept 4 times (between attempts 1-2, 2-3, 3-4, 4-5)
                    assert mock_sleep.call_count == 4
                    # Verify exponential delays: 1s, 2s, 4s, 8s
                    calls = [call.args[0] for call in mock_sleep.call_args_list]
                    assert calls == [1, 2, 4, 8]
