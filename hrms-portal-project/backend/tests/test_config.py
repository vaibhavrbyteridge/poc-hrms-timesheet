"""Tests for application configuration and environment variable validation."""

import os
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings


class TestSettings:
    """Test that Pydantic settings validates required environment variables."""

    @pytest.fixture
    def valid_env_vars(self) -> dict[str, str]:
        """Return a complete set of valid environment variables."""
        return {
            "DATABASE_URL": "postgresql+asyncpg://user:pass@localhost:5432/testdb",
            "REDIS_URL": "redis://localhost:6379/0",
            "JWT_SECRET_KEY": "test-secret-key-for-jwt-signing",
            "ENTRA_CLIENT_ID": "test-entra-client-id",
            "ENTRA_CLIENT_SECRET": "test-entra-client-secret",
            "ENTRA_TENANT_ID": "test-entra-tenant-id",
            "JIRA_BASE_URL": "https://company.atlassian.net",
            "JIRA_API_TOKEN": "test-jira-api-token",
            "JIRA_USER_EMAIL": "user@company.com",
            "GROQ_API_KEY": "test-groq-api-key",
            "MS_GRAPH_CLIENT_ID": "test-ms-graph-client-id",
            "MS_GRAPH_CLIENT_SECRET": "test-ms-graph-client-secret",
            "MS_GRAPH_TENANT_ID": "test-ms-graph-tenant-id",
        }

    def test_valid_settings_loads_successfully(self, valid_env_vars: dict[str, str]) -> None:
        """Settings should load without error when all required vars are set."""
        with patch.dict(os.environ, valid_env_vars, clear=True):
            settings = Settings()
            assert settings.database_url == valid_env_vars["DATABASE_URL"]
            assert settings.redis_url == valid_env_vars["REDIS_URL"]
            assert settings.jwt_secret_key == valid_env_vars["JWT_SECRET_KEY"]
            assert settings.groq_api_key == valid_env_vars["GROQ_API_KEY"]

    def test_missing_database_url_fails(self, valid_env_vars: dict[str, str]) -> None:
        """Settings should fail validation when DATABASE_URL is missing."""
        env = {k: v for k, v in valid_env_vars.items() if k != "DATABASE_URL"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "database_url" in str(exc_info.value).lower()

    def test_missing_redis_url_fails(self, valid_env_vars: dict[str, str]) -> None:
        """Settings should fail validation when REDIS_URL is missing."""
        env = {k: v for k, v in valid_env_vars.items() if k != "REDIS_URL"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "redis_url" in str(exc_info.value).lower()

    def test_missing_jwt_secret_fails(self, valid_env_vars: dict[str, str]) -> None:
        """Settings should fail validation when JWT_SECRET_KEY is missing."""
        env = {k: v for k, v in valid_env_vars.items() if k != "JWT_SECRET_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "jwt_secret_key" in str(exc_info.value).lower()

    def test_missing_groq_api_key_fails(self, valid_env_vars: dict[str, str]) -> None:
        """Settings should fail validation when GROQ_API_KEY is missing."""
        env = {k: v for k, v in valid_env_vars.items() if k != "GROQ_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            assert "groq_api_key" in str(exc_info.value).lower()

    def test_defaults_applied_when_optional_vars_missing(self, valid_env_vars: dict[str, str]) -> None:
        """Optional settings should use defaults when not provided."""
        with patch.dict(os.environ, valid_env_vars, clear=True):
            settings = Settings()
            assert settings.jwt_algorithm == "HS256"
            assert settings.jwt_expiry_minutes == 60
            assert settings.debug is False
            assert settings.bcrypt_work_factor == 12
            assert settings.app_name == "AI Timesheet Compliance Assistant"

    def test_allowed_origins_list_parsing(self, valid_env_vars: dict[str, str]) -> None:
        """allowed_origins should be parsed into a list of strings."""
        env = {**valid_env_vars, "ALLOWED_ORIGINS": "http://localhost:3000, https://app.example.com"}
        with patch.dict(os.environ, env, clear=True):
            settings = Settings()
            assert settings.allowed_origins_list == [
                "http://localhost:3000",
                "https://app.example.com",
            ]

    def test_all_required_vars_missing_fails(self) -> None:
        """Settings should fail with multiple errors when all required vars are missing."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings()
            error_str = str(exc_info.value).lower()
            assert "database_url" in error_str
            assert "redis_url" in error_str
            assert "jwt_secret_key" in error_str
