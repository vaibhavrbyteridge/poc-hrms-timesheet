"""Tests for the backend API endpoints."""
import sys
import os
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set test database
os.environ["DATABASE_URL"] = "sqlite:///./data/test_teams.db"

from backend.main import app

client = TestClient(app)


class TestHealthEndpoints:
    def test_root(self):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "Teams Compatibility Simulator"
        assert data["status"] == "running"

    def test_health(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestAuthEndpoints:
    def test_login_success(self):
        response = client.post("/api/auth/login", json={
            "email": "alice@contoso.com",
            "password": "password123"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["user"]["email"] == "alice@contoso.com"

    def test_login_invalid_credentials(self):
        response = client.post("/api/auth/login", json={
            "email": "alice@contoso.com",
            "password": "wrongpassword"
        })
        assert response.status_code == 401

    def test_get_current_user(self):
        # Login first
        login_response = client.post("/api/auth/login", json={
            "email": "alice@contoso.com",
            "password": "password123"
        })
        token = login_response.json()["access_token"]

        # Get current user
        response = client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}"
        })
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "alice@contoso.com"


class TestMessageEndpoints:
    def test_send_message(self):
        response = client.post("/api/messages", json={
            "channel_id": "channel-general",
            "text": "Hello, Teams!",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["content"] == "Hello, Teams!"
        assert data["channel_id"] == "channel-general"

    def test_get_messages(self):
        # Send a message first
        client.post("/api/messages", json={
            "channel_id": "channel-general",
            "text": "Test message for retrieval",
        })

        response = client.get("/api/messages/channel-general")
        assert response.status_code == 200
        data = response.json()
        assert "messages" in data
        assert len(data["messages"]) > 0


class TestActivityEndpoints:
    def test_post_message_activity(self):
        response = client.post("/api/activities", json={
            "type": "message",
            "channel_id": "msteams",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
            "text": "Bot message via activity",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "message"
        assert data["status"] == "accepted"

    def test_post_typing_activity(self):
        response = client.post("/api/activities", json={
            "type": "typing",
            "channel_id": "msteams",
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        assert response.json()["type"] == "typing"


class TestNotificationEndpoints:
    def test_create_notification(self):
        response = client.post("/api/notifications", json={
            "user_id": "user-001",
            "title": "Test Notification",
            "body": "This is a test",
            "notification_type": "info",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Test Notification"

    def test_get_notifications(self):
        response = client.get("/api/notifications")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_notification_count(self):
        response = client.get("/api/notifications/count")
        assert response.status_code == 200
        assert "unread_count" in response.json()


class TestConversationEndpoints:
    def test_get_conversations(self):
        response = client.get("/api/conversations")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0


class TestUserEndpoints:
    def test_get_users(self):
        response = client.get("/api/users")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

    def test_get_user_by_id(self):
        response = client.get("/api/users/user-001")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "user-001"
        assert data["email"] == "alice@contoso.com"

    def test_get_user_not_found(self):
        response = client.get("/api/users/nonexistent")
        assert response.status_code == 404
