"""Tests for adapter classes."""
import sys
import os
import pytest
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adapters.teams_adapter import TeamsAdapter, Activity
from adapters.bot_adapter import BotAdapter
from adapters.graph_adapter import GraphAdapter
from adapters.entra_adapter import EntraAdapter


class TestTeamsAdapter:
    def test_adapter_creation(self):
        adapter = TeamsAdapter(service_url="http://localhost:8003")
        assert adapter.service_url == "http://localhost:8003"

    def test_activity_model(self):
        activity = Activity(
            type="message",
            channel_id="msteams",
            text="Hello",
            from_account={"id": "user-001", "name": "Alice"},
            conversation={"id": "channel-general"},
        )
        assert activity.type == "message"
        assert activity.text == "Hello"

    @pytest.mark.asyncio
    async def test_handle_message_activity(self):
        adapter = TeamsAdapter()
        result = await adapter.handle_incoming_activity({
            "type": "message",
            "text": "Hello",
            "from": {"id": "user-001"},
            "conversation": {"id": "channel-general"},
        })
        assert result["type"] == "message"
        assert result["text"] == "Hello"

    @pytest.mark.asyncio
    async def test_handle_invoke_activity(self):
        adapter = TeamsAdapter()
        result = await adapter.handle_incoming_activity({
            "type": "invoke",
            "name": "cardAction",
            "value": {"action": "approve"},
            "conversation": {"id": "channel-general"},
        })
        assert result["type"] == "invoke"
        assert result["value"]["action"] == "approve"


class TestBotAdapter:
    def test_adapter_creation(self):
        adapter = BotAdapter(bot_endpoint="http://localhost:3978/api/messages")
        assert adapter.bot_endpoint == "http://localhost:3978/api/messages"

    @pytest.mark.asyncio
    async def test_process_bot_response(self):
        adapter = BotAdapter()
        result = await adapter.process_bot_response({
            "type": "message",
            "text": "Bot response",
            "attachments": [],
        })
        assert result["count"] == 1
        assert result["activities"][0]["text"] == "Bot response"

    @pytest.mark.asyncio
    async def test_send_proactive_message(self):
        adapter = BotAdapter()
        result = await adapter.send_proactive_message(
            conversation_id="channel-general",
            text="Proactive message",
        )
        assert result["type"] == "message"
        assert result["text"] == "Proactive message"


class TestGraphAdapter:
    def test_adapter_creation(self):
        adapter = GraphAdapter(base_url="http://localhost:8001")
        assert adapter.base_url == "http://localhost:8001"

    def test_set_token(self):
        adapter = GraphAdapter()
        adapter.set_token("test-token")
        assert adapter.access_token == "test-token"

    def test_headers_with_token(self):
        adapter = GraphAdapter(access_token="test-token")
        headers = adapter._headers()
        assert headers["Authorization"] == "Bearer test-token"

    def test_headers_without_token(self):
        adapter = GraphAdapter()
        headers = adapter._headers()
        assert "Authorization" not in headers


class TestEntraAdapter:
    def test_adapter_creation(self):
        adapter = EntraAdapter(base_url="http://localhost:8002")
        assert adapter.base_url == "http://localhost:8002"

    def test_get_authorization_url(self):
        adapter = EntraAdapter(base_url="http://localhost:8002")
        url = adapter.get_authorization_url(state="test-state")
        assert "oauth2/authorize" in url
        assert "client_id=" in url
        assert "state=test-state" in url
        assert "response_type=code" in url
