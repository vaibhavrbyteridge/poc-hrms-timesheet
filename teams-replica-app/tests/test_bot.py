"""Tests for Bot Service."""
import sys
import os
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["DATABASE_URL"] = "sqlite:///./data/test_teams.db"

from bot.main import app, proactive_messages_store

client = TestClient(app)


class TestBotEndpoints:
    def test_root(self):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["service"] == "Bot Service"

    def test_health(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    def test_message_echo(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "Hello bot",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "message"
        assert "Hello bot" in data["text"]

    def test_help_command(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/help",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "Available commands" in data["text"]

    def test_status_command(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/status",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        assert "operational" in response.json()["text"]

    def test_card_command(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/card",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "attachments" in data
        assert len(data["attachments"]) > 0
        assert data["attachments"][0]["contentType"] == "application/vnd.microsoft.card.adaptive"

    def test_confirm_command(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/confirm",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "attachments" in data
        card = data["attachments"][0]["content"]
        assert any("Confirmation" in str(b) for b in card["body"])

    def test_form_command(self):
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/form",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        data = response.json()
        card = data["attachments"][0]["content"]
        # Check for input fields
        input_types = [b["type"] for b in card["body"]]
        assert "Input.Text" in input_types

    def test_invoke_approve(self):
        response = client.post("/api/messages", json={
            "type": "invoke",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
            "value": {"action": "approve", "id": "test-001"},
        })
        assert response.status_code == 200
        assert "approved" in response.json()["text"]

    def test_invoke_reject(self):
        response = client.post("/api/messages", json={
            "type": "invoke",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
            "value": {"action": "reject"},
        })
        assert response.status_code == 200
        assert "rejected" in response.json()["text"]

    def test_typing_activity(self):
        response = client.post("/api/messages", json={
            "type": "typing",
            "from_account": {"id": "user-001"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        assert response.json()["status"] == "acknowledged"

    def test_conversation_update(self):
        response = client.post("/api/messages", json={
            "type": "conversationUpdate",
            "from_account": {"id": "user-001"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        assert "Welcome" in response.json()["text"]


class TestBot001Routing:
    """Tests for bot-001 conversation routing (Task 8.1, Req 1.1, 1.2, 1.4)."""

    def test_bot001_message_without_external_url(self):
        """When EXTERNAL_BOT_URL is not set, bot-001 messages fall through to echo."""
        # Since bot_adapter is None when EXTERNAL_BOT_URL is not set,
        # messages in bot-001 will go through default echo response
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "Hello HRMS",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "message"
        # Without EXTERNAL_BOT_URL set, falls through to default echo
        assert "Hello HRMS" in data["text"]

    @patch("bot.main.bot_adapter")
    def test_bot001_forwards_all_messages(self, mock_adapter):
        """All messages in bot-001 are forwarded without filtering (Req 1.1, 1.2)."""
        mock_adapter.forward_to_bot = AsyncMock(return_value={
            "type": "message",
            "text": "Response from HRMS",
            "from": {"id": "bot-001", "name": "Teams Bot"},
            "conversation": {"id": "bot-001"},
        })

        response = client.post("/api/messages", json={
            "type": "message",
            "text": "What did I work on today?",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        data = response.json()
        assert data["text"] == "Response from HRMS"
        mock_adapter.forward_to_bot.assert_called_once()

    @patch("bot.main.bot_adapter")
    def test_bot001_forwards_without_prefix_required(self, mock_adapter):
        """Messages don't need @bot prefix in bot-001 (Req 1.2)."""
        mock_adapter.forward_to_bot = AsyncMock(return_value={
            "type": "message",
            "text": "Processed",
            "from": {"id": "bot-001", "name": "Teams Bot"},
            "conversation": {"id": "bot-001"},
        })

        # A plain message without any prefix
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "fill my timesheet for today",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        mock_adapter.forward_to_bot.assert_called_once_with(
            text="fill my timesheet for today",
            conversation_id="bot-001",
            from_id="user-001",
            from_name="Alice",
            email="alice@example.com",
            value=None,
        )

    @patch("bot.main.bot_adapter")
    def test_bot001_includes_email_in_forward(self, mock_adapter):
        """Email field is included when forwarding (Req 2.1)."""
        mock_adapter.forward_to_bot = AsyncMock(return_value={
            "type": "message",
            "text": "OK",
            "conversation": {"id": "bot-001"},
        })

        response = client.post("/api/messages", json={
            "type": "message",
            "text": "test",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@byteridge.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        call_kwargs = mock_adapter.forward_to_bot.call_args.kwargs
        assert call_kwargs["email"] == "alice@byteridge.com"

    @patch("bot.main.bot_adapter")
    def test_bot001_unavailable_error(self, mock_adapter):
        """Returns user-friendly error when HRMS is unreachable (Req 1.4)."""
        mock_adapter.forward_to_bot = AsyncMock(return_value={
            "status": "unavailable",
            "message": "Bot endpoint not reachable",
        })

        response = client.post("/api/messages", json={
            "type": "message",
            "text": "Hello",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "temporarily unavailable" in data["text"]

    @patch("bot.main.bot_adapter")
    def test_bot001_error_status_handling(self, mock_adapter):
        """Returns user-friendly error when HRMS returns error status."""
        mock_adapter.forward_to_bot = AsyncMock(return_value={
            "status": "error",
            "code": 500,
        })

        response = client.post("/api/messages", json={
            "type": "message",
            "text": "Hello",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "temporarily unavailable" in data["text"]

    @patch("bot.main.bot_adapter")
    def test_bot001_exception_handling(self, mock_adapter):
        """Returns user-friendly error when an unexpected exception occurs (Req 1.4)."""
        mock_adapter.forward_to_bot = AsyncMock(side_effect=Exception("Connection refused"))

        response = client.post("/api/messages", json={
            "type": "message",
            "text": "Hello",
            "from_account": {"id": "user-001", "name": "Alice", "email": "alice@example.com"},
            "conversation": {"id": "bot-001"},
        })
        assert response.status_code == 200
        data = response.json()
        assert "temporarily unavailable" in data["text"]

    def test_non_bot001_still_uses_commands(self):
        """Non-bot-001 conversations still handle built-in commands."""
        response = client.post("/api/messages", json={
            "type": "message",
            "text": "/help",
            "from_account": {"id": "user-001", "name": "Alice"},
            "conversation": {"id": "channel-general"},
        })
        assert response.status_code == 200
        assert "Available commands" in response.json()["text"]


class TestProactiveEndpoint:
    """Tests for POST /api/proactive endpoint (Task 8.1, Req 6.3)."""

    def setup_method(self):
        """Clear proactive messages store before each test."""
        proactive_messages_store.clear()

    def test_receive_proactive_message(self):
        """Successfully receives and stores a proactive message."""
        response = client.post("/api/proactive", json={
            "user_id": "user-001",
            "conversation_id": "bot-001",
            "notification_type": "reminder",
            "text": "You have not filled today's timesheet.",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "delivered"
        assert data["conversation_id"] == "bot-001"
        assert "message_id" in data

    def test_proactive_message_stored(self):
        """Proactive messages are stored for user delivery."""
        client.post("/api/proactive", json={
            "user_id": "user-001",
            "conversation_id": "bot-001",
            "notification_type": "alert",
            "text": "Timesheet deadline approaching.",
        })
        assert len(proactive_messages_store) == 1
        msg = proactive_messages_store[0]
        assert msg["text"] == "Timesheet deadline approaching."
        assert msg["recipient"]["id"] == "user-001"
        assert msg["notification_type"] == "alert"

    def test_proactive_default_conversation(self):
        """Default conversation_id is bot-001."""
        response = client.post("/api/proactive", json={
            "user_id": "user-002",
            "notification_type": "follow_up",
            "text": "Would you like to update your timesheet?",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["conversation_id"] == "bot-001"

    def test_get_proactive_messages(self):
        """GET /api/proactive/{user_id} returns pending messages."""
        # Send two proactive messages
        client.post("/api/proactive", json={
            "user_id": "user-001",
            "notification_type": "reminder",
            "text": "Message 1",
        })
        client.post("/api/proactive", json={
            "user_id": "user-001",
            "notification_type": "alert",
            "text": "Message 2",
        })

        # Retrieve messages for user-001
        response = client.get("/api/proactive/user-001")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        assert len(data["messages"]) == 2

    def test_get_proactive_clears_after_retrieval(self):
        """Messages are cleared after retrieval."""
        client.post("/api/proactive", json={
            "user_id": "user-001",
            "notification_type": "reminder",
            "text": "Message 1",
        })

        # First retrieval
        response = client.get("/api/proactive/user-001")
        assert response.json()["count"] == 1

        # Second retrieval should be empty
        response = client.get("/api/proactive/user-001")
        assert response.json()["count"] == 0

    def test_proactive_with_attachments(self):
        """Proactive messages support attachments."""
        response = client.post("/api/proactive", json={
            "user_id": "user-001",
            "conversation_id": "bot-001",
            "notification_type": "reminder",
            "text": "Here's your timesheet summary",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {}}],
        })
        assert response.status_code == 200
        msg = proactive_messages_store[0]
        assert msg["attachments"] is not None
        assert len(msg["attachments"]) == 1
