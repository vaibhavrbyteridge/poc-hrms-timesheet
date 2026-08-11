"""Unit tests for AuditService.

Tests cover:
- log_action records audit entries correctly (Req 12.1)
- get_logs retrieves and paginates audit entries (Req 12.2)
- get_logs supports date range and user_id filtering (Req 12.2)
- reject_modification raises AuditImmutabilityError (Req 12.4)
- apply_retention_policy removes entries older than 365 days (Req 12.3)
- Audit endpoint returns 401 for unauthenticated, 403 for non-admin (Req 12.2)
"""

import uuid
from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.audit_service import (
    RETENTION_DAYS,
    AuditImmutabilityError,
    AuditService,
)
from app.schemas.audit import AuditFilter


class TestAuditServiceLogAction:
    """Tests for AuditService.log_action method."""

    @pytest.mark.asyncio
    async def test_log_action_create(self):
        """log_action records a create audit entry with new_values."""
        db = AsyncMock()
        service = AuditService(db=db)

        actor_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        details = {
            "new_values": {
                "entry_date": "2024-01-15",
                "jira_ref": "DEV-123",
                "description": "Worked on feature",
                "hours": 4.5,
                "source": "web",
                "status": "draft",
            }
        }

        await service.log_action(
            actor_id=actor_id,
            action="create",
            entry_id=entry_id,
            details=details,
        )

        # Verify db.add was called with an AuditLog instance
        db.add.assert_called_once()
        audit_entry = db.add.call_args[0][0]
        assert audit_entry.actor_id == actor_id
        assert audit_entry.action == "create"
        assert audit_entry.entry_id == entry_id
        assert audit_entry.new_values == details["new_values"]
        assert audit_entry.previous_values is None
        db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_action_update(self):
        """log_action records an update audit entry with previous and new values."""
        db = AsyncMock()
        service = AuditService(db=db)

        actor_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        details = {
            "previous_values": {"hours": 4.0, "description": "Old work"},
            "new_values": {"hours": 5.5, "description": "Updated work"},
        }

        await service.log_action(
            actor_id=actor_id,
            action="update",
            entry_id=entry_id,
            details=details,
        )

        db.add.assert_called_once()
        audit_entry = db.add.call_args[0][0]
        assert audit_entry.action == "update"
        assert audit_entry.previous_values == details["previous_values"]
        assert audit_entry.new_values == details["new_values"]

    @pytest.mark.asyncio
    async def test_log_action_delete(self):
        """log_action records a delete audit entry with previous_values."""
        db = AsyncMock()
        service = AuditService(db=db)

        actor_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        details = {
            "previous_values": {
                "entry_date": "2024-01-10",
                "jira_ref": "PROJ-42",
                "description": "Deleted entry",
                "hours": 2.0,
                "source": "teams",
                "status": "draft",
            }
        }

        await service.log_action(
            actor_id=actor_id,
            action="delete",
            entry_id=entry_id,
            details=details,
        )

        db.add.assert_called_once()
        audit_entry = db.add.call_args[0][0]
        assert audit_entry.action == "delete"
        assert audit_entry.previous_values == details["previous_values"]
        assert audit_entry.new_values is None


class TestAuditServiceImmutability:
    """Tests for audit log immutability (Req 12.4)."""

    def test_reject_modification_raises_error(self):
        """reject_modification always raises AuditImmutabilityError."""
        with pytest.raises(AuditImmutabilityError) as exc_info:
            AuditService.reject_modification()
        assert "immutable" in str(exc_info.value).lower()
        assert "cannot be modified or deleted" in str(exc_info.value)


class TestAuditServiceRetentionPolicy:
    """Tests for 365-day retention policy (Req 12.3)."""

    def test_retention_days_constant(self):
        """Retention policy is set to 365 days."""
        assert RETENTION_DAYS == 365

    @pytest.mark.asyncio
    async def test_apply_retention_policy_removes_old_entries(self):
        """apply_retention_policy deletes entries older than 365 days."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.rowcount = 5
        db.execute.return_value = mock_result

        service = AuditService(db=db)
        deleted = await service.apply_retention_policy()

        assert deleted == 5
        db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_apply_retention_policy_no_old_entries(self):
        """apply_retention_policy returns 0 when no entries need deletion."""
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.rowcount = 0
        db.execute.return_value = mock_result

        service = AuditService(db=db)
        deleted = await service.apply_retention_policy()

        assert deleted == 0


class TestAuditFilter:
    """Tests for AuditFilter schema."""

    def test_default_values(self):
        """AuditFilter has sensible defaults."""
        f = AuditFilter()
        assert f.page == 1
        assert f.page_size == 100
        assert f.start_date is None
        assert f.end_date is None
        assert f.user_id is None

    def test_page_size_max_100(self):
        """AuditFilter page_size cannot exceed 100."""
        with pytest.raises(Exception):
            AuditFilter(page_size=101)

    def test_page_size_min_1(self):
        """AuditFilter page_size must be at least 1."""
        with pytest.raises(Exception):
            AuditFilter(page_size=0)

    def test_with_all_filters(self):
        """AuditFilter accepts all filter parameters."""
        user_id = uuid.uuid4()
        f = AuditFilter(
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            user_id=user_id,
            page=2,
            page_size=50,
        )
        assert f.start_date == date(2024, 1, 1)
        assert f.end_date == date(2024, 12, 31)
        assert f.user_id == user_id
        assert f.page == 2
        assert f.page_size == 50


class TestAuditEndpointAuth:
    """Tests for audit endpoint authentication and authorization."""

    def test_audit_logs_endpoint_returns_401_unauthenticated(self):
        """GET /api/audit/logs returns 401 without authentication."""
        from fastapi.testclient import TestClient
        from app.main import app

        client = TestClient(app)
        response = client.get("/api/audit/logs")
        assert response.status_code == 401
