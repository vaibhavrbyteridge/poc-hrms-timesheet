"""Tests for Mock Graph API service."""
import sys
import os
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["DATABASE_URL"] = "sqlite:///./data/test_teams.db"

from mock_graph.main import app

client = TestClient(app)


class TestGraphEndpoints:
    def test_root(self):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["service"] == "Mock Graph API"

    def test_get_me(self):
        response = client.get("/me")
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "displayName" in data
        assert "mail" in data

    def test_get_my_events(self):
        response = client.get("/me/events")
        assert response.status_code == 200
        data = response.json()
        assert "value" in data
        assert isinstance(data["value"], list)

    def test_get_my_chats(self):
        response = client.get("/me/chats")
        assert response.status_code == 200
        data = response.json()
        assert "value" in data
        assert isinstance(data["value"], list)

    def test_get_my_messages(self):
        response = client.get("/me/messages")
        assert response.status_code == 200
        data = response.json()
        assert "value" in data
        assert isinstance(data["value"], list)

    def test_get_my_calendar(self):
        response = client.get("/me/calendar")
        assert response.status_code == 200
        data = response.json()
        assert "value" in data

    def test_send_message(self):
        response = client.post("/me/sendMessage", json={
            "chatId": "channel-general",
            "body": {"contentType": "text", "content": "Hello from Graph!"},
        })
        assert response.status_code == 200
        data = response.json()
        assert data["body"]["content"] == "Hello from Graph!"

    def test_create_event(self):
        response = client.post("/me/events", json={
            "subject": "Test Meeting",
            "start": {"dateTime": "2024-12-20T10:00:00", "timeZone": "UTC"},
            "end": {"dateTime": "2024-12-20T11:00:00", "timeZone": "UTC"},
            "isOnlineMeeting": True,
        })
        assert response.status_code == 200
        data = response.json()
        assert data["subject"] == "Test Meeting"
        assert data["isOnlineMeeting"] == True

    def test_get_user(self):
        response = client.get("/users/user-001")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "user-001"

    def test_get_user_not_found(self):
        response = client.get("/users/nonexistent")
        assert response.status_code == 404
