"""Tests for UserService and user profile endpoints.

Tests verify:
- GET /api/users/me returns the current user's profile (Req 2.1, 2.5)
- GET /api/users returns all users (admin-only, max 100) (Req 2.3, 2.4)
- User profile includes correct fields with nullable manager fields (Req 2.1, 2.2, 2.5)
- Non-admin users get 403 on /api/users (Req 2.4)
- /api/users/me is accessible by any authenticated user (Req 2.1)
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from app.middleware.auth import JwtAuthMiddleware, RoleCheckMiddleware
from app.routers.users import router as users_router


# =============================================================================
# Test configuration
# =============================================================================

JWT_SECRET = "test-secret-key-for-user-tests"
JWT_ALGORITHM = "HS256"


def create_test_token(
    user_id: str = "user-123",
    role: str = "user",
    expired: bool = False,
) -> str:
    """Create a JWT token for testing."""
    now = datetime.now(tz=timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=60)
    payload = {
        "sub": user_id,
        "role": role,
        "exp": exp,
        "iat": now,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def make_mock_user(
    user_id=None,
    name="John Doe",
    email="john@example.com",
    employee_id="EMP001",
    role="user",
    manager_name=None,
    manager_email=None,
):
    """Create a mock User object."""
    user = MagicMock()
    user.id = user_id or uuid4()
    user.name = name
    user.email = email
    user.employee_id = employee_id
    user.role = role
    user.manager_name = manager_name
    user.manager_email = manager_email
    return user


def create_test_app(mock_user_service) -> FastAPI:
    """Create a FastAPI app with mock UserService for testing."""
    app = FastAPI()

    # Add middleware
    app.add_middleware(RoleCheckMiddleware)
    app.add_middleware(
        JwtAuthMiddleware,
        jwt_secret_key=JWT_SECRET,
        jwt_algorithm=JWT_ALGORITHM,
    )

    # Override dependency
    from app.routers.users import get_user_service

    app.dependency_overrides[get_user_service] = lambda: mock_user_service

    app.include_router(users_router)
    return app


# =============================================================================
# GET /api/users/me tests
# =============================================================================


class TestGetMyProfile:
    """Test GET /api/users/me endpoint."""

    def test_returns_user_profile(self):
        """Authenticated user gets their own profile (Req 2.1)."""
        user_id = str(uuid4())
        mock_user = make_mock_user(user_id=user_id, name="Alice Smith", email="alice@co.com")
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="user")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert body["name"] == "Alice Smith"
        assert body["email"] == "alice@co.com"
        assert body["employee_id"] == "EMP001"
        assert body["role"] == "user"

    def test_returns_profile_with_null_manager(self):
        """Profile with no manager returns null manager fields (Req 2.5)."""
        user_id = str(uuid4())
        mock_user = make_mock_user(user_id=user_id, manager_name=None, manager_email=None)
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="user")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert body["manager_name"] is None
        assert body["manager_email"] is None

    def test_returns_profile_with_manager(self):
        """Profile with manager returns manager fields populated (Req 2.1)."""
        user_id = str(uuid4())
        mock_user = make_mock_user(
            user_id=user_id,
            manager_name="Bob Manager",
            manager_email="bob@co.com",
        )
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="user")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert body["manager_name"] == "Bob Manager"
        assert body["manager_email"] == "bob@co.com"

    def test_user_not_found_returns_404(self):
        """Non-existent user returns 404."""
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = None

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=str(uuid4()), role="user")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 404

    def test_accessible_by_user_role(self):
        """GET /api/users/me is accessible by 'user' role (not admin-only)."""
        user_id = str(uuid4())
        mock_user = make_mock_user(user_id=user_id)
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="user")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_accessible_by_admin_role(self):
        """GET /api/users/me is also accessible by 'admin' role."""
        user_id = str(uuid4())
        mock_user = make_mock_user(user_id=user_id, role="admin")
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="admin")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200

    def test_no_token_returns_401(self):
        """No token on /api/users/me returns 401."""
        mock_service = AsyncMock()
        app = create_test_app(mock_service)
        client = TestClient(app)

        response = client.get("/api/users/me")
        assert response.status_code == 401

    def test_profile_includes_all_required_fields(self):
        """Response includes id, name, email, employee_id, role, manager fields (Req 2.1)."""
        user_id = str(uuid4())
        mock_user = make_mock_user(
            user_id=user_id,
            name="Test User",
            email="test@example.com",
            employee_id="EMP999",
            role="admin",
            manager_name="Big Boss",
            manager_email="boss@example.com",
        )
        mock_service = AsyncMock()
        mock_service.get_profile.return_value = mock_user

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(user_id=user_id, role="admin")

        response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert "id" in body
        assert "name" in body
        assert "email" in body
        assert "employee_id" in body
        assert "role" in body
        assert "manager_name" in body
        assert "manager_email" in body


# =============================================================================
# GET /api/users tests (admin-only)
# =============================================================================


class TestListUsers:
    """Test GET /api/users endpoint."""

    def test_admin_gets_user_list(self):
        """Admin role gets list of all users (Req 2.3)."""
        users = [
            make_mock_user(name="User A", email="a@co.com", employee_id="EMP001"),
            make_mock_user(name="User B", email="b@co.com", employee_id="EMP002"),
        ]
        mock_service = AsyncMock()
        mock_service.list_users.return_value = (users, 2)

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(role="admin")

        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert len(body["items"]) == 2

    def test_user_role_returns_403(self):
        """User role accessing /api/users returns 403 (Req 2.4)."""
        mock_service = AsyncMock()
        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(role="user")

        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403

    def test_no_token_returns_401(self):
        """No token accessing /api/users returns 401."""
        mock_service = AsyncMock()
        app = create_test_app(mock_service)
        client = TestClient(app)

        response = client.get("/api/users")
        assert response.status_code == 401

    def test_response_includes_total(self):
        """Response includes total count of all users."""
        users = [make_mock_user()]
        mock_service = AsyncMock()
        mock_service.list_users.return_value = (users, 50)

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(role="admin")

        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 50
        assert len(body["items"]) == 1

    def test_each_user_has_role_field(self):
        """Each user profile has a role of 'user' or 'admin' (Req 2.2)."""
        users = [
            make_mock_user(role="user"),
            make_mock_user(role="admin", email="admin@co.com", employee_id="EMP002"),
        ]
        mock_service = AsyncMock()
        mock_service.list_users.return_value = (users, 2)

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(role="admin")

        response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        body = response.json()
        roles = [item["role"] for item in body["items"]]
        assert all(r in ("user", "admin") for r in roles)

    def test_service_called_with_limit_100(self):
        """list_users is called with max limit of 100 (Req 2.3)."""
        mock_service = AsyncMock()
        mock_service.list_users.return_value = ([], 0)

        app = create_test_app(mock_service)
        client = TestClient(app)
        token = create_test_token(role="admin")

        client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
        mock_service.list_users.assert_called_once_with(limit=100)
