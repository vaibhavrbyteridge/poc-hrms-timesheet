"""Tests for Role-Based Access Control (RBAC).

Tests verify:
- 403 for "user" role accessing admin-only endpoints (Req 13.2)
- 403 for missing/unrecognised role claims (Req 13.4)
- 401 for missing/expired JWT (Req 13.5)
- Admin role granted access to admin endpoints (Req 13.1, 13.3)
- The require_role dependency works per-route
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from app.dependencies import require_role
from app.middleware.auth import (
    ADMIN_PATH_EXCEPTIONS,
    ADMIN_PATHS,
    JwtAuthMiddleware,
    PUBLIC_PATHS,
    RoleCheckMiddleware,
    VALID_ROLES,
)


# =============================================================================
# Test configuration
# =============================================================================

JWT_SECRET = "test-secret-key-for-rbac-tests"
JWT_ALGORITHM = "HS256"


def create_test_token(
    user_id: str = "user-123",
    role: str | None = "user",
    expired: bool = False,
    extra_claims: dict | None = None,
) -> str:
    """Create a JWT token for testing.

    Args:
        user_id: The subject claim (user ID).
        role: The role claim. Pass None to omit it entirely.
        expired: If True, create an already-expired token.
        extra_claims: Additional claims to include.

    Returns:
        An encoded JWT string.
    """
    now = datetime.now(tz=timezone.utc)
    if expired:
        exp = now - timedelta(minutes=5)
        iat = now - timedelta(minutes=65)
    else:
        exp = now + timedelta(minutes=60)
        iat = now

    payload = {
        "sub": user_id,
        "exp": exp,
        "iat": iat,
    }

    # Only include role if explicitly provided (allows testing missing role)
    if role is not None:
        payload["role"] = role

    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with auth + RBAC middleware for testing.

    Sets up:
    - A public endpoint (/api/health)
    - Admin-only endpoints (/api/audit/logs, /api/users, /api/compliance/reports)
    - A regular authenticated endpoint (/api/timesheets)
    """
    app = FastAPI()

    # Add middleware in reverse order (Starlette processes last-added first)
    app.add_middleware(RoleCheckMiddleware)
    app.add_middleware(
        JwtAuthMiddleware,
        jwt_secret_key=JWT_SECRET,
        jwt_algorithm=JWT_ALGORITHM,
    )

    @app.get("/api/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/api/audit/logs")
    async def audit_logs():
        return {"items": [], "total": 0}

    @app.get("/api/users")
    async def list_users():
        return {"items": [], "total": 0}

    @app.post("/api/users")
    async def create_user():
        return {"id": "new-user"}

    @app.get("/api/users/me")
    async def get_me():
        return {"id": "current-user"}

    @app.get("/api/compliance/reports")
    async def compliance_reports():
        return {"reports": []}

    @app.get("/api/timesheets")
    async def get_timesheets():
        return {"items": [], "total": 0}

    return app


def create_dependency_test_app() -> FastAPI:
    """Create an app using require_role dependency for per-route RBAC testing."""
    app = FastAPI()

    # Add JWT middleware only (no RoleCheckMiddleware - relying on dependency)
    app.add_middleware(
        JwtAuthMiddleware,
        jwt_secret_key=JWT_SECRET,
        jwt_algorithm=JWT_ALGORITHM,
    )

    @app.get("/admin-only", dependencies=[Depends(require_role("admin"))])
    async def admin_endpoint():
        return {"access": "granted"}

    @app.get("/any-authenticated", dependencies=[Depends(require_role("user", "admin"))])
    async def any_auth_endpoint():
        return {"access": "granted"}

    @app.get("/admin-data")
    async def admin_data(role: str = Depends(require_role("admin"))):
        return {"role": role}

    return app


# =============================================================================
# Middleware RBAC tests
# =============================================================================


class TestRoleCheckMiddleware:
    """Test the RoleCheckMiddleware for enforcing admin-only paths."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client with middleware-based RBAC."""
        return TestClient(create_test_app())

    def test_admin_paths_includes_required_endpoints(self):
        """ADMIN_PATHS should cover user management, audit logs, and compliance reports."""
        assert "/api/audit/logs" in ADMIN_PATHS
        assert "/api/users" in ADMIN_PATHS
        assert "/api/compliance/reports" in ADMIN_PATHS

    # -------------------------------------------------------------------------
    # 401 - Missing/expired JWT (Req 13.5)
    # -------------------------------------------------------------------------

    def test_no_token_returns_401(self, client: TestClient):
        """Request without JWT to protected endpoint returns 401."""
        response = client.get("/api/timesheets")
        assert response.status_code == 401
        body = response.json()
        assert "detail" in body

    def test_expired_token_returns_401(self, client: TestClient):
        """Request with expired JWT returns 401."""
        token = create_test_token(expired=True)
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401

    def test_malformed_token_returns_401(self, client: TestClient):
        """Request with malformed JWT returns 401."""
        response = client.get("/api/timesheets", headers={"Authorization": "Bearer not.a.valid.jwt"})
        assert response.status_code == 401

    def test_no_bearer_prefix_returns_401(self, client: TestClient):
        """Request with token but no Bearer prefix returns 401."""
        token = create_test_token()
        response = client.get("/api/timesheets", headers={"Authorization": token})
        assert response.status_code == 401

    # -------------------------------------------------------------------------
    # 403 - Missing/unrecognised role (Req 13.4)
    # -------------------------------------------------------------------------

    def test_missing_role_claim_returns_403(self, client: TestClient):
        """JWT with no role claim returns 403 on any protected endpoint."""
        token = create_test_token(role=None)
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
        body = response.json()
        assert "invalid" in body["detail"].lower() or "missing" in body["detail"].lower()

    def test_unrecognised_role_returns_403(self, client: TestClient):
        """JWT with unrecognised role claim returns 403."""
        token = create_test_token(role="superuser")
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
        body = response.json()
        assert "invalid" in body["detail"].lower() or "missing" in body["detail"].lower()

    def test_empty_string_role_returns_403(self, client: TestClient):
        """JWT with empty string role returns 403."""
        token = create_test_token(role="")
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    # -------------------------------------------------------------------------
    # 403 - User role accessing admin endpoints (Req 13.2)
    # -------------------------------------------------------------------------

    def test_user_role_accessing_audit_logs_returns_403(self, client: TestClient):
        """User role accessing /api/audit/logs returns 403."""
        token = create_test_token(role="user")
        response = client.get("/api/audit/logs", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
        body = response.json()
        assert "insufficient" in body["detail"].lower() or "permission" in body["detail"].lower()

    def test_user_role_accessing_users_list_returns_403(self, client: TestClient):
        """User role accessing /api/users returns 403."""
        token = create_test_token(role="user")
        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_user_role_accessing_compliance_reports_returns_403(self, client: TestClient):
        """User role accessing /api/compliance/reports returns 403."""
        token = create_test_token(role="user")
        response = client.get("/api/compliance/reports", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_user_role_creating_user_returns_403(self, client: TestClient):
        """User role POSTing to /api/users (create user) returns 403."""
        token = create_test_token(role="user")
        response = client.post("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    # -------------------------------------------------------------------------
    # Admin access granted (Req 13.1, 13.3)
    # -------------------------------------------------------------------------

    def test_admin_role_accesses_audit_logs(self, client: TestClient):
        """Admin role accessing /api/audit/logs returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/api/audit/logs", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_admin_role_accesses_users_list(self, client: TestClient):
        """Admin role accessing /api/users returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_admin_role_accesses_compliance_reports(self, client: TestClient):
        """Admin role accessing /api/compliance/reports returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/api/compliance/reports", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_admin_role_creates_user(self, client: TestClient):
        """Admin role POSTing to /api/users returns 200."""
        token = create_test_token(role="admin")
        response = client.post("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    # -------------------------------------------------------------------------
    # User role accesses non-admin authenticated endpoints
    # -------------------------------------------------------------------------

    def test_user_role_accesses_timesheets(self, client: TestClient):
        """User role accessing /api/timesheets returns 200."""
        token = create_test_token(role="user")
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_admin_role_accesses_timesheets(self, client: TestClient):
        """Admin role accessing /api/timesheets also returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    # -------------------------------------------------------------------------
    # Public paths bypass auth entirely
    # -------------------------------------------------------------------------

    def test_public_path_no_auth_required(self, client: TestClient):
        """Public paths (/api/health) don't require authentication."""
        response = client.get("/api/health")
        assert response.status_code == 200

    # -------------------------------------------------------------------------
    # Sub-paths of admin paths are also restricted
    # -------------------------------------------------------------------------

    def test_user_role_accessing_users_me_returns_200(self, client: TestClient):
        """User role accessing /api/users/me returns 200 (not admin-only)."""
        token = create_test_token(role="user")
        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_admin_role_accessing_users_me_returns_200(self, client: TestClient):
        """Admin role accessing /api/users/me returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200


# =============================================================================
# require_role dependency tests
# =============================================================================


class TestRequireRoleDependency:
    """Test the require_role FastAPI dependency for per-route RBAC."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client with dependency-based RBAC."""
        return TestClient(create_dependency_test_app())

    def test_admin_only_with_admin_token(self, client: TestClient):
        """Admin role accessing admin-only dependency endpoint returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json() == {"access": "granted"}

    def test_admin_only_with_user_token_returns_403(self, client: TestClient):
        """User role accessing admin-only dependency endpoint returns 403."""
        token = create_test_token(role="user")
        response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
        assert "insufficient" in response.json()["detail"].lower() or "permission" in response.json()["detail"].lower()

    def test_admin_only_with_no_token_returns_401(self, client: TestClient):
        """No token accessing admin-only dependency endpoint returns 401."""
        response = client.get("/admin-only")
        assert response.status_code == 401

    def test_admin_only_with_invalid_role_returns_403(self, client: TestClient):
        """Unrecognised role accessing admin-only dependency endpoint returns 403."""
        token = create_test_token(role="manager")
        response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_admin_only_with_missing_role_returns_403(self, client: TestClient):
        """Missing role claim accessing admin-only dependency endpoint returns 403."""
        token = create_test_token(role=None)
        response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_any_authenticated_with_user_token(self, client: TestClient):
        """User role accessing user+admin endpoint returns 200."""
        token = create_test_token(role="user")
        response = client.get("/any-authenticated", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_any_authenticated_with_admin_token(self, client: TestClient):
        """Admin role accessing user+admin endpoint returns 200."""
        token = create_test_token(role="admin")
        response = client.get("/any-authenticated", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_any_authenticated_with_invalid_role_returns_403(self, client: TestClient):
        """Unrecognised role accessing user+admin endpoint returns 403."""
        token = create_test_token(role="viewer")
        response = client.get("/any-authenticated", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_dependency_returns_role_value(self, client: TestClient):
        """require_role dependency returns the user's role for use in handler."""
        token = create_test_token(role="admin")
        response = client.get("/admin-data", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json() == {"role": "admin"}

    def test_expired_token_returns_401(self, client: TestClient):
        """Expired JWT returns 401 before role check runs."""
        token = create_test_token(role="admin", expired=True)
        response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


# =============================================================================
# Response body structure tests
# =============================================================================


class TestResponseStructure:
    """Test that error responses have proper structure."""

    @pytest.fixture
    def client(self) -> TestClient:
        return TestClient(create_test_app())

    def test_401_response_has_detail(self, client: TestClient):
        """401 responses include a detail message."""
        response = client.get("/api/timesheets")
        assert response.status_code == 401
        body = response.json()
        assert "detail" in body

    def test_403_response_has_detail(self, client: TestClient):
        """403 responses include a detail message indicating the reason."""
        token = create_test_token(role="user")
        response = client.get("/api/audit/logs", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
        body = response.json()
        assert "detail" in body

    def test_403_insufficient_permissions_message(self, client: TestClient):
        """403 for user→admin indicates insufficient permissions."""
        token = create_test_token(role="user")
        response = client.get("/api/audit/logs", headers={"Authorization": f"Bearer {token}"})
        body = response.json()
        assert "insufficient permissions" in body["detail"].lower()

    def test_403_invalid_role_message(self, client: TestClient):
        """403 for invalid role indicates invalid or missing role."""
        token = create_test_token(role="unknown")
        response = client.get("/api/timesheets", headers={"Authorization": f"Bearer {token}"})
        body = response.json()
        assert "invalid" in body["detail"].lower() or "missing" in body["detail"].lower()
