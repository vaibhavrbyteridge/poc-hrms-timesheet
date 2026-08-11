"""Tests for global exception handlers and the health endpoint."""

import os
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.error_handlers import register_exception_handlers
from app.exceptions import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.middleware.logging import CorrelationIdMiddleware


def create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with exception handlers for testing."""
    app = FastAPI()
    app.add_middleware(CorrelationIdMiddleware)
    register_exception_handlers(app)

    @app.get("/test/unhandled")
    async def raise_unhandled():
        raise RuntimeError("Something unexpected happened in /some/internal/path.py")

    @app.get("/test/validation")
    async def raise_validation():
        raise ValidationError(
            "Validation failed",
            field_errors=[
                {"field": "hours", "message": "Must be between 0.25 and 24.00", "type": "value_error"},
                {"field": "jira_ref", "message": "Invalid format", "type": "value_error"},
            ],
        )

    @app.get("/test/auth")
    async def raise_auth():
        raise AuthenticationError("Token expired")

    @app.get("/test/forbidden")
    async def raise_forbidden():
        raise AuthorizationError()

    @app.get("/test/not-found")
    async def raise_not_found():
        raise NotFoundError("Entry not found")

    @app.get("/test/conflict")
    async def raise_conflict():
        raise ConflictError("Entry already approved")

    @app.get("/test/base-error")
    async def raise_base_error():
        raise AppError("Generic app error")

    return app


@pytest.fixture
def client():
    """Create a test client for the test app.

    raise_server_exceptions=False is needed because BaseHTTPMiddleware
    re-raises exceptions that happen in route handlers before the exception
    handler can process them via the ASGI interface. Setting this to False
    lets us test the actual HTTP response returned by the exception handler.
    """
    app = create_test_app()
    return TestClient(app, raise_server_exceptions=False)


class TestUnhandledExceptionHandler:
    """Test that unhandled exceptions return safe 500 responses (Req 16.3, 16.5)."""

    def test_returns_500_status(self, client: TestClient) -> None:
        """Unhandled exceptions should return 500 status."""
        response = client.get("/test/unhandled")
        assert response.status_code == 500

    def test_returns_generic_message(self, client: TestClient) -> None:
        """Response should contain a generic message, not the actual error."""
        response = client.get("/test/unhandled")
        data = response.json()
        assert data["detail"] == "An internal error occurred. Please try again later."

    def test_includes_correlation_id(self, client: TestClient) -> None:
        """Response should include a correlation_id for tracing."""
        response = client.get("/test/unhandled")
        data = response.json()
        assert "correlation_id" in data
        assert len(data["correlation_id"]) > 0

    def test_never_exposes_stack_trace(self, client: TestClient) -> None:
        """Response body should never contain stack traces or file paths."""
        response = client.get("/test/unhandled")
        body = response.text
        assert "Traceback" not in body
        assert ".py" not in body
        assert "internal/path" not in body
        assert "RuntimeError" not in body

    def test_has_empty_errors_list(self, client: TestClient) -> None:
        """Response should include an empty errors list."""
        response = client.get("/test/unhandled")
        data = response.json()
        assert data["errors"] == []


class TestAppErrorHandler:
    """Test that AppError subclasses are handled correctly."""

    def test_validation_error_returns_422(self, client: TestClient) -> None:
        """ValidationError should return 422 with field errors."""
        response = client.get("/test/validation")
        assert response.status_code == 422
        data = response.json()
        assert data["detail"] == "Validation failed"
        assert len(data["errors"]) == 2
        assert data["errors"][0]["field"] == "hours"
        assert data["errors"][1]["field"] == "jira_ref"
        assert "correlation_id" in data

    def test_authentication_error_returns_401(self, client: TestClient) -> None:
        """AuthenticationError should return 401."""
        response = client.get("/test/auth")
        assert response.status_code == 401
        data = response.json()
        assert data["detail"] == "Token expired"
        assert "correlation_id" in data
        assert data["errors"] == []

    def test_authorization_error_returns_403(self, client: TestClient) -> None:
        """AuthorizationError should return 403."""
        response = client.get("/test/forbidden")
        assert response.status_code == 403
        data = response.json()
        assert data["detail"] == "Access denied. Insufficient permissions."
        assert "correlation_id" in data

    def test_not_found_error_returns_404(self, client: TestClient) -> None:
        """NotFoundError should return 404."""
        response = client.get("/test/not-found")
        assert response.status_code == 404
        data = response.json()
        assert data["detail"] == "Entry not found"
        assert "correlation_id" in data

    def test_conflict_error_returns_409(self, client: TestClient) -> None:
        """ConflictError should return 409."""
        response = client.get("/test/conflict")
        assert response.status_code == 409
        data = response.json()
        assert data["detail"] == "Entry already approved"
        assert "correlation_id" in data

    def test_base_app_error_returns_500(self, client: TestClient) -> None:
        """Base AppError should return 500."""
        response = client.get("/test/base-error")
        assert response.status_code == 500
        data = response.json()
        assert data["detail"] == "Generic app error"
        assert "correlation_id" in data


class TestHealthEndpoint:
    """Test the GET /api/health endpoint (Req 15.1)."""

    @pytest.fixture
    def health_client(self):
        """Create a test client with the health router."""
        from app.routers.health import router

        app = FastAPI()
        app.add_middleware(CorrelationIdMiddleware)
        app.include_router(router)
        return TestClient(app)

    @patch("app.routers.health._check_database", new_callable=AsyncMock)
    @patch("app.routers.health._check_cache", new_callable=AsyncMock)
    def test_healthy_when_all_connected(
        self, mock_cache: AsyncMock, mock_db: AsyncMock, health_client: TestClient
    ) -> None:
        """Health endpoint returns healthy when DB and cache are connected."""
        mock_db.return_value = "connected"
        mock_cache.return_value = "connected"

        response = health_client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert data["cache"] == "connected"

    @patch("app.routers.health._check_database", new_callable=AsyncMock)
    @patch("app.routers.health._check_cache", new_callable=AsyncMock)
    def test_degraded_when_db_disconnected(
        self, mock_cache: AsyncMock, mock_db: AsyncMock, health_client: TestClient
    ) -> None:
        """Health endpoint returns degraded when DB is disconnected."""
        mock_db.return_value = "disconnected"
        mock_cache.return_value = "connected"

        response = health_client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "disconnected"
        assert data["cache"] == "connected"

    @patch("app.routers.health._check_database", new_callable=AsyncMock)
    @patch("app.routers.health._check_cache", new_callable=AsyncMock)
    def test_degraded_when_cache_disconnected(
        self, mock_cache: AsyncMock, mock_db: AsyncMock, health_client: TestClient
    ) -> None:
        """Health endpoint returns degraded when cache is disconnected."""
        mock_db.return_value = "connected"
        mock_cache.return_value = "disconnected"

        response = health_client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "connected"
        assert data["cache"] == "disconnected"

    @patch("app.routers.health._check_database", new_callable=AsyncMock)
    @patch("app.routers.health._check_cache", new_callable=AsyncMock)
    def test_degraded_when_both_disconnected(
        self, mock_cache: AsyncMock, mock_db: AsyncMock, health_client: TestClient
    ) -> None:
        """Health endpoint returns degraded when both DB and cache are down."""
        mock_db.return_value = "disconnected"
        mock_cache.return_value = "disconnected"

        response = health_client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "disconnected"
        assert data["cache"] == "disconnected"
