"""Unit tests for AuthService.

Tests cover:
- JWT token generation and validation (Req 1.3)
- bcrypt password hashing with work factor ≥ 12 (Req 18.4)
- Account lockout after 5 failed attempts (Req 1.6)
- Opaque error responses (Req 1.2)
- Credential length validation (handled by Pydantic schema, Req 1.7)
"""

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import bcrypt
import pytest
from jose import jwt

from app.config import Settings
from app.services.auth_service import (
    AccountLockedError,
    AuthService,
    InvalidCredentialsError,
    InvalidTokenError,
    LOCKOUT_WINDOW_SECONDS,
    MAX_FAILED_ATTEMPTS,
)


# =============================================================================
# Fixtures and helpers
# =============================================================================


def make_settings(**overrides) -> Settings:
    """Create a Settings instance with test defaults."""
    defaults = {
        "database_url": "postgresql+asyncpg://test:test@localhost:5432/test",
        "redis_url": "redis://localhost:6379/0",
        "jwt_secret_key": "test-secret-key-for-jwt-signing",
        "jwt_algorithm": "HS256",
        "jwt_expiry_minutes": 60,
        "entra_client_id": "test-client-id",
        "entra_client_secret": "test-client-secret",
        "entra_tenant_id": "test-tenant-id",
        "jira_base_url": "https://test.atlassian.net",
        "jira_api_token": "test-jira-token",
        "jira_user_email": "test@example.com",
        "groq_api_key": "test-groq-key",
        "ms_graph_client_id": "test-graph-id",
        "ms_graph_client_secret": "test-graph-secret",
        "ms_graph_tenant_id": "test-graph-tenant",
        "bcrypt_work_factor": 12,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def make_mock_user(email="user@example.com", password="securepassword123"):
    """Create a mock user object with bcrypt-hashed password."""
    user = MagicMock()
    user.id = uuid4()
    user.email = email
    user.name = "Test User"
    user.employee_id = "EMP001"
    user.role = "user"
    user.manager_name = None
    user.manager_email = None
    user.password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")
    return user


# =============================================================================
# Password hashing tests (Req 18.4)
# =============================================================================


class TestPasswordHashing:
    """Tests for bcrypt password hashing."""

    def test_hash_password_produces_valid_bcrypt(self):
        """Hashed password should be a valid bcrypt hash."""
        hashed = AuthService.hash_password("mypassword123")
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

    def test_hash_password_uses_work_factor_12(self):
        """Default work factor should be 12."""
        hashed = AuthService.hash_password("mypassword123")
        # bcrypt hash format: $2b$12$...
        parts = hashed.split("$")
        assert int(parts[2]) == 12

    def test_hash_password_custom_work_factor(self):
        """Should support custom work factor."""
        hashed = AuthService.hash_password("mypassword123", work_factor=14)
        parts = hashed.split("$")
        assert int(parts[2]) == 14

    def test_hash_password_verifiable(self):
        """Hashed password should verify against the original."""
        password = "mypassword123"
        hashed = AuthService.hash_password(password)
        assert bcrypt.checkpw(password.encode(), hashed.encode())

    def test_different_passwords_different_hashes(self):
        """Different passwords should produce different hashes."""
        hash1 = AuthService.hash_password("password1")
        hash2 = AuthService.hash_password("password2")
        assert hash1 != hash2

    def test_same_password_different_hashes_due_to_salt(self):
        """Same password hashed twice should produce different hashes (salted)."""
        hash1 = AuthService.hash_password("samepassword")
        hash2 = AuthService.hash_password("samepassword")
        assert hash1 != hash2


# =============================================================================
# JWT token generation tests (Req 1.3)
# =============================================================================


class TestTokenGeneration:
    """Tests for JWT token generation and validation."""

    def test_generate_token_contains_required_claims(self):
        """Generated token should contain sub, role, email, exp, iat."""
        settings = make_settings()
        user = make_mock_user()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        token = service._generate_token(user)
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])

        assert payload["sub"] == str(user.id)
        assert payload["role"] == user.role
        assert payload["email"] == user.email
        assert "exp" in payload
        assert "iat" in payload

    def test_token_expires_after_configured_minutes(self):
        """Token expiry should match jwt_expiry_minutes setting."""
        settings = make_settings(jwt_expiry_minutes=60)
        user = make_mock_user()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        token = service._generate_token(user)
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])

        iat = datetime.fromtimestamp(payload["iat"], tz=timezone.utc)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        delta = exp - iat

        assert delta == timedelta(minutes=60)

    @pytest.mark.asyncio
    async def test_validate_token_success(self):
        """Valid token should be accepted."""
        settings = make_settings()
        user = make_mock_user()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        token = service._generate_token(user)
        payload = await service.validate_token(token)

        assert payload["sub"] == str(user.id)
        assert payload["role"] == user.role

    @pytest.mark.asyncio
    async def test_validate_token_expired(self):
        """Expired token should raise InvalidTokenError."""
        settings = make_settings(jwt_expiry_minutes=0)
        user = make_mock_user()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        # Create a token that's already expired
        now = datetime.now(tz=timezone.utc)
        expired_payload = {
            "sub": str(user.id),
            "role": user.role,
            "email": user.email,
            "exp": now - timedelta(minutes=5),
            "iat": now - timedelta(minutes=65),
        }
        token = jwt.encode(expired_payload, settings.jwt_secret_key, algorithm="HS256")

        with pytest.raises(InvalidTokenError):
            await service.validate_token(token)

    @pytest.mark.asyncio
    async def test_validate_token_malformed(self):
        """Malformed token should raise InvalidTokenError."""
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        with pytest.raises(InvalidTokenError):
            await service.validate_token("not.a.valid.token")

    @pytest.mark.asyncio
    async def test_validate_token_wrong_secret(self):
        """Token signed with wrong secret should raise InvalidTokenError."""
        settings = make_settings()
        user = make_mock_user()
        service = AuthService(settings=settings, db=AsyncMock(), redis=AsyncMock())

        # Sign with a different secret
        payload = {
            "sub": str(user.id),
            "role": user.role,
            "email": user.email,
            "exp": datetime.now(tz=timezone.utc) + timedelta(hours=1),
            "iat": datetime.now(tz=timezone.utc),
        }
        token = jwt.encode(payload, "wrong-secret", algorithm="HS256")

        with pytest.raises(InvalidTokenError):
            await service.validate_token(token)


# =============================================================================
# Account lockout tests (Req 1.6)
# =============================================================================


class TestAccountLockout:
    """Tests for account lockout logic."""

    @pytest.mark.asyncio
    async def test_no_lockout_when_no_attempts(self):
        """Account should not be locked when no failed attempts exist."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        result = await service.check_lockout("user@example.com")
        assert result is False

    @pytest.mark.asyncio
    async def test_no_lockout_under_threshold(self):
        """Account should not be locked with fewer than 5 failed attempts."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value="4")
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        result = await service.check_lockout("user@example.com")
        assert result is False

    @pytest.mark.asyncio
    async def test_lockout_at_threshold(self):
        """Account should be locked at exactly 5 failed attempts."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value="5")
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        result = await service.check_lockout("user@example.com")
        assert result is True

    @pytest.mark.asyncio
    async def test_lockout_above_threshold(self):
        """Account should be locked with more than 5 failed attempts."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value="7")
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        result = await service.check_lockout("user@example.com")
        assert result is True

    @pytest.mark.asyncio
    async def test_record_failed_attempt_increments(self):
        """Recording a failed attempt should increment the Redis counter."""
        redis_mock = AsyncMock()
        redis_mock.incr = AsyncMock(return_value=1)
        redis_mock.expire = AsyncMock()
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        count = await service.record_failed_attempt("user@example.com")

        assert count == 1
        redis_mock.incr.assert_called_once_with("lockout:user@example.com")
        redis_mock.expire.assert_called_once_with(
            "lockout:user@example.com", LOCKOUT_WINDOW_SECONDS
        )

    @pytest.mark.asyncio
    async def test_record_failed_attempt_no_expire_on_subsequent(self):
        """TTL should only be set on the first attempt (when count == 1)."""
        redis_mock = AsyncMock()
        redis_mock.incr = AsyncMock(return_value=3)
        redis_mock.expire = AsyncMock()
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        count = await service.record_failed_attempt("user@example.com")

        assert count == 3
        redis_mock.expire.assert_not_called()

    @pytest.mark.asyncio
    async def test_reset_failed_attempts_deletes_key(self):
        """Resetting should delete the lockout key from Redis."""
        redis_mock = AsyncMock()
        redis_mock.delete = AsyncMock()
        settings = make_settings()
        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        await service.reset_failed_attempts("user@example.com")

        redis_mock.delete.assert_called_once_with("lockout:user@example.com")


# =============================================================================
# Authentication flow tests (Req 1.1, 1.2)
# =============================================================================


class TestAuthentication:
    """Tests for the full authentication flow."""

    @pytest.mark.asyncio
    async def test_authenticate_success(self):
        """Valid credentials should return a token response."""
        settings = make_settings()
        user = make_mock_user(email="user@example.com", password="securepassword123")

        # Mock DB returning the user
        db_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=user)
        db_mock.execute = AsyncMock(return_value=result_mock)

        # Mock Redis - no lockout
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.delete = AsyncMock()

        service = AuthService(settings=settings, db=db_mock, redis=redis_mock)
        result = await service.authenticate("user@example.com", "securepassword123")

        assert "access_token" in result
        assert result["token_type"] == "bearer"
        assert result["expires_in"] == 3600  # 60 minutes

    @pytest.mark.asyncio
    async def test_authenticate_wrong_password_raises_opaque_error(self):
        """Wrong password should raise InvalidCredentialsError (opaque)."""
        settings = make_settings()
        user = make_mock_user(email="user@example.com", password="correctpassword")

        db_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=user)
        db_mock.execute = AsyncMock(return_value=result_mock)

        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.incr = AsyncMock(return_value=1)
        redis_mock.expire = AsyncMock()

        service = AuthService(settings=settings, db=db_mock, redis=redis_mock)

        with pytest.raises(InvalidCredentialsError) as exc_info:
            await service.authenticate("user@example.com", "wrongpassword!")

        # Opaque message - doesn't reveal which credential is wrong
        assert "Invalid username or password" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_authenticate_nonexistent_user_raises_opaque_error(self):
        """Non-existent user should raise InvalidCredentialsError (same as wrong password)."""
        settings = make_settings()

        db_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=None)
        db_mock.execute = AsyncMock(return_value=result_mock)

        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.incr = AsyncMock(return_value=1)
        redis_mock.expire = AsyncMock()

        service = AuthService(settings=settings, db=db_mock, redis=redis_mock)

        with pytest.raises(InvalidCredentialsError) as exc_info:
            await service.authenticate("nonexistent@example.com", "anypassword!")

        # Same opaque message as wrong password (Req 1.2)
        assert "Invalid username or password" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_authenticate_locked_account_raises_locked_error(self):
        """Locked account should raise AccountLockedError before checking credentials."""
        settings = make_settings()

        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value="5")  # At lockout threshold

        service = AuthService(settings=settings, db=AsyncMock(), redis=redis_mock)

        with pytest.raises(AccountLockedError):
            await service.authenticate("locked@example.com", "anypassword!")

    @pytest.mark.asyncio
    async def test_authenticate_success_resets_failed_attempts(self):
        """Successful authentication should reset failed attempts counter."""
        settings = make_settings()
        user = make_mock_user(email="user@example.com", password="securepassword123")

        db_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=user)
        db_mock.execute = AsyncMock(return_value=result_mock)

        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.delete = AsyncMock()

        service = AuthService(settings=settings, db=db_mock, redis=redis_mock)
        await service.authenticate("user@example.com", "securepassword123")

        redis_mock.delete.assert_called_once_with("lockout:user@example.com")

    @pytest.mark.asyncio
    async def test_error_opacity_same_structure(self):
        """Error for wrong user and wrong password should have identical structure."""
        settings = make_settings()
        user = make_mock_user(email="real@example.com", password="correctpass!")

        # Test with wrong password (user exists)
        db_mock = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none = MagicMock(return_value=user)
        db_mock.execute = AsyncMock(return_value=result_mock)

        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.incr = AsyncMock(return_value=1)
        redis_mock.expire = AsyncMock()

        service = AuthService(settings=settings, db=db_mock, redis=redis_mock)

        error_msg_1 = None
        try:
            await service.authenticate("real@example.com", "wrongpass!!")
        except InvalidCredentialsError as e:
            error_msg_1 = str(e)

        # Test with wrong user (user doesn't exist)
        db_mock2 = AsyncMock()
        result_mock2 = MagicMock()
        result_mock2.scalar_one_or_none = MagicMock(return_value=None)
        db_mock2.execute = AsyncMock(return_value=result_mock2)

        service2 = AuthService(settings=settings, db=db_mock2, redis=redis_mock)

        error_msg_2 = None
        try:
            await service2.authenticate("fake@example.com", "anypass1234!")
        except InvalidCredentialsError as e:
            error_msg_2 = str(e)

        # Both errors should have the same message (opaque)
        assert error_msg_1 is not None
        assert error_msg_2 is not None
        assert error_msg_1 == error_msg_2
        assert error_msg_1 == "Invalid username or password."
