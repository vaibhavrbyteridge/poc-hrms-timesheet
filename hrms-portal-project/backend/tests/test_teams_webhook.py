"""Tests for Teams Bot webhook router.

Tests cover:
- POST /api/teams/messages processes Bot Framework Activity (Req 10.1)
- Email-based user resolution (Req 2.2)
- Message validation (≤2000 chars) (Req 10.1)
- Forward to ChatService with source="teams" within 5 seconds (Req 10.5)
- ChatService timeout handling (5 seconds → error message) (Req 10.5)
- ChatService unavailability handling (Req 10.5)
- Non-message activity types handled gracefully
- Card action submissions (approve/reject) (Req 5.3, 5.4)
- BotConversationService message storage (Req 8.2)
- ResponseFormatter integration (Req 7.4)
- Error handling: unknown user (404), invalid activity (422)
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.exceptions import UserNotFoundError
from app.routers.teams_webhook import (
    get_bot_conversation_service,
    get_chat_service,
    get_response_formatter,
    get_user_mapping_service,
    router as teams_webhook_router,
)
from app.schemas.chat import ChatResponse
from app.services.response_formatter import ResponseFormatter


# =============================================================================
# Test configuration
# =============================================================================


def create_test_app(
    mock_chat_service,
    mock_user_mapping_service,
    mock_bot_conversation_service,
    response_formatter=None,
) -> FastAPI:
    """Create a minimal FastAPI app with Teams webhook router for testing.

    Note: Teams webhook does not require JWT auth middleware since
    Bot Framework uses its own authentication mechanism (Bot Framework token).
    """
    app = FastAPI()
    app.dependency_overrides[get_chat_service] = lambda: mock_chat_service
    app.dependency_overrides[get_user_mapping_service] = lambda: mock_user_mapping_service
    app.dependency_overrides[get_bot_conversation_service] = lambda: mock_bot_conversation_service
    app.dependency_overrides[get_response_formatter] = lambda: (
        response_formatter or ResponseFormatter()
    )
    app.include_router(teams_webhook_router)
    return app


@pytest.fixture
def mock_user():
    """Create a mock HRMS user."""
    user = MagicMock()
    user.id = uuid4()
    user.email = "vaibhavr@byteridge.com"
    user.name = "Vaibhav R"
    return user


@pytest.fixture
def mock_chat_service():
    """Create a mock ChatService."""
    service = AsyncMock()
    service.process_message = AsyncMock(
        return_value=ChatResponse(
            reply="Here's your timesheet summary.",
            suggestions=[],
            follow_up=None,
        )
    )
    return service


@pytest.fixture
def mock_user_mapping_service(mock_user):
    """Create a mock UserMappingService."""
    service = AsyncMock()
    service.resolve_user = AsyncMock(return_value=mock_user)
    service.ensure_bot_user = AsyncMock(return_value=MagicMock())
    return service


@pytest.fixture
def mock_bot_conversation_service():
    """Create a mock BotConversationService."""
    service = AsyncMock()
    service.get_or_create_conversation = AsyncMock(return_value=MagicMock())
    service.store_message = AsyncMock(return_value=MagicMock())
    return service


@pytest.fixture
def client(mock_chat_service, mock_user_mapping_service, mock_bot_conversation_service):
    """Create a test client with mocked dependencies."""
    app = create_test_app(
        mock_chat_service,
        mock_user_mapping_service,
        mock_bot_conversation_service,
    )
    return TestClient(app)


@pytest.fixture
def valid_activity():
    """Return a valid Bot Framework message activity payload with email."""
    return {
        "type": "message",
        "id": "activity-123",
        "timestamp": "2024-01-15T10:00:00Z",
        "text": "What did I do today?",
        "channelId": "msteams",
        "from": {
            "id": "user-teams-id-123",
            "name": "Vaibhav R",
            "aadObjectId": "aad-object-id-456",
            "email": "vaibhavr@byteridge.com",
        },
        "conversation": {
            "id": "bot-001",
            "conversationType": "personal",
        },
        "serviceUrl": "https://smba.trafficmanager.net/teams/",
    }


# =============================================================================
# POST /api/teams/messages - Message Processing Tests
# =============================================================================


class TestTeamsMessagesEndpoint:
    """Tests for POST /api/teams/messages."""

    def test_successful_message_processing(
        self, client, valid_activity, mock_chat_service, mock_user
    ):
        """A valid message activity should be forwarded to ChatService and return a reply."""
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert body["type"] == "message"
        assert body["text"] == "Here's your timesheet summary."

        # Verify ChatService was called with source="teams" and resolved user_id
        mock_chat_service.process_message.assert_called_once()
        call_kwargs = mock_chat_service.process_message.call_args.kwargs
        assert call_kwargs["source"] == "teams"
        assert call_kwargs["message"] == "What did I do today?"
        assert call_kwargs["user_id"] == mock_user.id

    def test_message_length_within_limit(
        self, client, valid_activity, mock_chat_service
    ):
        """Messages up to 2000 characters should be processed successfully."""
        valid_activity["text"] = "a" * 2000
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        mock_chat_service.process_message.assert_called_once()

    def test_message_exceeds_2000_chars(
        self, client, valid_activity, mock_chat_service
    ):
        """Messages over 2000 characters should return an error without calling ChatService."""
        valid_activity["text"] = "a" * 2001
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "2000 characters" in body["text"]
        mock_chat_service.process_message.assert_not_called()

    def test_empty_message_text(self, client, valid_activity, mock_chat_service):
        """Empty message text should return a prompt without calling ChatService."""
        valid_activity["text"] = ""
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "send a message" in body["text"].lower()
        mock_chat_service.process_message.assert_not_called()

    def test_null_message_text(self, client, valid_activity, mock_chat_service):
        """Null message text should be handled gracefully."""
        valid_activity["text"] = None
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "send a message" in body["text"].lower()
        mock_chat_service.process_message.assert_not_called()

    def test_whitespace_only_message(self, client, valid_activity, mock_chat_service):
        """Whitespace-only messages should be treated as empty."""
        valid_activity["text"] = "   \t\n   "
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "send a message" in body["text"].lower()
        mock_chat_service.process_message.assert_not_called()


# =============================================================================
# Email-Based User Resolution Tests (Req 2.2)
# =============================================================================


class TestEmailUserResolution:
    """Tests for email-based user resolution (Req 2.2)."""

    def test_missing_email_returns_422(self, client, valid_activity):
        """Activity without email in from field should return 422."""
        del valid_activity["from"]["email"]
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 422
        body = response.json()
        assert "email required" in body["detail"].lower()

    def test_null_email_returns_422(self, client, valid_activity):
        """Activity with null email should return 422."""
        valid_activity["from"]["email"] = None
        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 422
        body = response.json()
        assert "email required" in body["detail"].lower()

    def test_unknown_user_returns_404(
        self, mock_chat_service, mock_bot_conversation_service
    ):
        """Email not matching any HRMS user should return 404."""
        mock_user_mapping = AsyncMock()
        mock_user_mapping.resolve_user = AsyncMock(
            side_effect=UserNotFoundError(
                message="No HRMS user found for email: unknown@example.com"
            )
        )
        mock_user_mapping.ensure_bot_user = AsyncMock()

        app = create_test_app(
            mock_chat_service,
            mock_user_mapping,
            mock_bot_conversation_service,
        )
        client = TestClient(app)

        activity = {
            "type": "message",
            "text": "Hello",
            "from": {
                "id": "user-unknown",
                "name": "Unknown",
                "email": "unknown@example.com",
            },
            "conversation": {"id": "bot-001", "conversationType": "personal"},
        }
        response = client.post("/api/teams/messages", json=activity)

        assert response.status_code == 404
        body = response.json()
        assert body["detail"]["error"] == "user_not_recognized"

    def test_ensure_bot_user_called(
        self, client, valid_activity, mock_user_mapping_service
    ):
        """ensure_bot_user should be called to update the bot_users mapping table."""
        client.post("/api/teams/messages", json=valid_activity)

        mock_user_mapping_service.ensure_bot_user.assert_called_once_with(
            teams_user_id="user-teams-id-123",
            email="vaibhavr@byteridge.com",
            display_name="Vaibhav R",
        )


# =============================================================================
# BotConversationService Tests (Req 8.2, 8.6)
# =============================================================================


class TestBotConversationService:
    """Tests for BotConversationService wiring."""

    def test_get_or_create_conversation_called(
        self, client, valid_activity, mock_bot_conversation_service, mock_user
    ):
        """get_or_create_conversation should be called with user_id and conversation_id."""
        client.post("/api/teams/messages", json=valid_activity)

        mock_bot_conversation_service.get_or_create_conversation.assert_called_once_with(
            user_id=mock_user.id,
            conversation_id="bot-001",
        )

    def test_user_message_stored(
        self, client, valid_activity, mock_bot_conversation_service
    ):
        """User messages should be stored via BotConversationService."""
        client.post("/api/teams/messages", json=valid_activity)

        # Should have at least 2 calls: one for user message, one for bot response
        calls = mock_bot_conversation_service.store_message.call_args_list
        assert len(calls) >= 2

        # First call should be the user message
        user_msg_kwargs = calls[0].kwargs
        assert user_msg_kwargs["conversation_id"] == "bot-001"
        assert user_msg_kwargs["sender_type"] == "user"
        assert user_msg_kwargs["content"] == "What did I do today?"
        assert user_msg_kwargs["message_format"] == "text"

    def test_bot_response_stored(
        self, client, valid_activity, mock_bot_conversation_service
    ):
        """Bot responses should be stored via BotConversationService."""
        client.post("/api/teams/messages", json=valid_activity)

        calls = mock_bot_conversation_service.store_message.call_args_list
        assert len(calls) >= 2

        # Second call should be the bot response
        bot_msg_kwargs = calls[1].kwargs
        assert bot_msg_kwargs["conversation_id"] == "bot-001"
        assert bot_msg_kwargs["sender_type"] == "bot"
        assert bot_msg_kwargs["content"] == "Here's your timesheet summary."
        assert bot_msg_kwargs["message_format"] == "text"


# =============================================================================
# ChatService Timeout Tests (Req 10.5)
# =============================================================================


class TestChatServiceTimeout:
    """Tests for ChatService timeout handling (Req 10.5)."""

    def test_chat_service_timeout_returns_error_message(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService exceeds 5-second timeout, return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=asyncio.TimeoutError()
        )

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()
        assert "try again" in body["text"].lower()

    def test_chat_service_exception_returns_error_message(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService raises an exception, return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=Exception("Connection refused")
        )

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()


# =============================================================================
# Non-Message Activity Tests
# =============================================================================


class TestNonMessageActivities:
    """Tests for non-message activity types."""

    def test_conversation_update_returns_empty(self, client, mock_chat_service):
        """conversationUpdate activities should be handled without calling ChatService."""
        activity = {
            "type": "conversationUpdate",
            "id": "activity-456",
            "channelId": "msteams",
            "from": {"id": "user-123", "email": "test@example.com"},
            "conversation": {"id": "conv-789"},
        }
        response = client.post("/api/teams/messages", json=activity)

        assert response.status_code == 200
        body = response.json()
        assert body["type"] == "message"
        mock_chat_service.process_message.assert_not_called()

    def test_invoke_activity_returns_empty(self, client, mock_chat_service):
        """invoke activities should be handled without calling ChatService."""
        activity = {
            "type": "invoke",
            "id": "activity-789",
            "channelId": "msteams",
            "from": {"id": "user-123", "email": "test@example.com"},
            "conversation": {"id": "conv-789"},
        }
        response = client.post("/api/teams/messages", json=activity)

        assert response.status_code == 200
        mock_chat_service.process_message.assert_not_called()


# =============================================================================
# Adaptive Card Response Tests (Req 4.3)
# =============================================================================


class TestAdaptiveCardResponse:
    """Tests for Adaptive Card rendering in responses (Req 4.3)."""

    def test_suggestions_rendered_as_adaptive_cards(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService returns suggestions, they should be rendered as Adaptive Cards."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Here are your suggestions:",
                suggestions=[
                    {
                        "project_name": "DEV Project",
                        "description": "Sprint planning meeting",
                        "hours": 1.5,
                        "jira_ref": "DEV-456",
                        "entry_id": "entry-id-1",
                    }
                ],
                follow_up=None,
            )
        )

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert body["attachments"] is not None
        assert len(body["attachments"]) == 1

        card = body["attachments"][0]
        assert card["contentType"] == "application/vnd.microsoft.card.adaptive"

    def test_adaptive_card_has_exactly_two_action_submit_elements(
        self, client, valid_activity, mock_chat_service
    ):
        """Each Adaptive Card must have exactly 2 Action.Submit elements."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Suggestions:",
                suggestions=[
                    {
                        "project_name": "INFRA",
                        "description": "Code review",
                        "hours": 2.0,
                        "jira_ref": "INFRA-789",
                        "entry_id": "entry-id-2",
                    }
                ],
                follow_up=None,
            )
        )

        response = client.post("/api/teams/messages", json=valid_activity)

        card = response.json()["attachments"][0]
        content = card["content"]
        actions = content["actions"]
        # Exactly 2 actions
        assert len(actions) == 2
        # Both must be Action.Submit type
        assert actions[0]["type"] == "Action.Submit"
        assert actions[1]["type"] == "Action.Submit"
        # Approve and reject
        assert actions[0]["data"]["action"] == "approve"
        assert actions[1]["data"]["action"] == "reject"

    def test_multiple_suggestions_render_multiple_adaptive_cards(
        self, client, valid_activity, mock_chat_service
    ):
        """Multiple suggestions should produce multiple Adaptive Card attachments."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Your day:",
                suggestions=[
                    {
                        "project_name": "API",
                        "description": "Meeting A",
                        "hours": 1.0,
                        "jira_ref": "API-10",
                        "entry_id": "e1",
                    },
                    {
                        "project_name": "API",
                        "description": "Meeting B",
                        "hours": 0.5,
                        "jira_ref": "API-11",
                        "entry_id": "e2",
                    },
                ],
                follow_up=None,
            )
        )

        response = client.post("/api/teams/messages", json=valid_activity)
        body = response.json()
        assert len(body["attachments"]) == 2

    def test_adaptive_card_entry_id_passed_to_action_data(
        self, client, valid_activity, mock_chat_service
    ):
        """Each Action.Submit must carry the entry_id in its data payload."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="",
                suggestions=[
                    {
                        "project_name": "TEST",
                        "description": "Unit tests",
                        "hours": 2.0,
                        "jira_ref": "TEST-42",
                        "entry_id": "unique-entry-abc",
                    }
                ],
                follow_up=None,
            )
        )

        response = client.post("/api/teams/messages", json=valid_activity)
        card = response.json()["attachments"][0]
        actions = card["content"]["actions"]

        assert actions[0]["data"]["entry_id"] == "unique-entry-abc"
        assert actions[1]["data"]["entry_id"] == "unique-entry-abc"


# =============================================================================
# Follow-up Response Tests (Req 4.4)
# =============================================================================


class TestFollowUpResponse:
    """Tests for follow-up prompt in responses."""

    def test_follow_up_included_in_response(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService returns follow_up, it should be included in the response."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="I've logged your hours.",
                suggestions=[],
                follow_up="Would you like to add another entry?",
            )
        )

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert body["text"] == "I've logged your hours."
        assert body["follow_up"] == "Would you like to add another entry?"


# =============================================================================
# Approve Action Tests (Req 5.3)
# =============================================================================


class TestApproveAction:
    """Tests for approve action handling (Req 5.3)."""

    def test_approve_sends_confirmation_to_chat_service(
        self, client, valid_activity, mock_chat_service
    ):
        """Approve click should send confirmation message to ChatService."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Entry approved and saved.",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "approve", "entry_id": "entry-xyz"}

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        mock_chat_service.process_message.assert_called_once()
        call_kwargs = mock_chat_service.process_message.call_args.kwargs
        assert "approve" in call_kwargs["message"]
        assert "entry-xyz" in call_kwargs["message"]
        assert call_kwargs["source"] == "teams"

    def test_approve_displays_success_acknowledgment(
        self, client, valid_activity, mock_chat_service
    ):
        """Approve action should display success acknowledgment to user."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Your timesheet entry has been approved and saved.",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "approve", "entry_id": "entry-123"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "approved" in body["text"].lower() or "saved" in body["text"].lower()

    def test_approve_fallback_acknowledgment_when_chatservice_returns_empty_reply(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService returns empty reply, approve should show default success message."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "approve", "entry_id": "entry-empty"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert (
            "approved" in body["text"].lower()
            or "saved" in body["text"].lower()
            or "persisted" in body["text"].lower()
        )

    def test_approve_timeout_returns_unavailable_message(
        self, client, valid_activity, mock_chat_service
    ):
        """Approve action timeout should return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=asyncio.TimeoutError()
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "approve", "entry_id": "entry-timeout"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()

    def test_approve_exception_returns_unavailable_message(
        self, client, valid_activity, mock_chat_service
    ):
        """Approve action exception should return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=Exception("Connection error")
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "approve", "entry_id": "entry-error"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()


# =============================================================================
# Reject Action Tests (Req 5.4)
# =============================================================================


class TestRejectAction:
    """Tests for reject action handling (Req 5.4)."""

    def test_reject_notifies_chat_service_to_discard(
        self, client, valid_activity, mock_chat_service
    ):
        """Reject click should notify ChatService to discard the suggestion."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Entry rejected and discarded.",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "reject", "entry_id": "entry-abc"}

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        mock_chat_service.process_message.assert_called_once()
        call_kwargs = mock_chat_service.process_message.call_args.kwargs
        assert "reject" in call_kwargs["message"]
        assert "entry-abc" in call_kwargs["message"]
        assert call_kwargs["source"] == "teams"

    def test_reject_displays_rejection_acknowledgment(
        self, client, valid_activity, mock_chat_service
    ):
        """Reject action should display rejection acknowledgment to user."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="Suggestion has been discarded.",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "reject", "entry_id": "entry-456"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "discard" in body["text"].lower() or "reject" in body["text"].lower()

    def test_reject_fallback_acknowledgment_when_chatservice_returns_empty_reply(
        self, client, valid_activity, mock_chat_service
    ):
        """When ChatService returns empty reply, reject should show default rejection message."""
        mock_chat_service.process_message = AsyncMock(
            return_value=ChatResponse(
                reply="",
                suggestions=[],
                follow_up=None,
            )
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "reject", "entry_id": "entry-empty-rej"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "reject" in body["text"].lower() or "discard" in body["text"].lower()

    def test_reject_timeout_returns_unavailable_message(
        self, client, valid_activity, mock_chat_service
    ):
        """Reject action timeout should return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=asyncio.TimeoutError()
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "reject", "entry_id": "entry-timeout-rej"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()

    def test_reject_exception_returns_unavailable_message(
        self, client, valid_activity, mock_chat_service
    ):
        """Reject action exception should return service unavailable message."""
        mock_chat_service.process_message = AsyncMock(
            side_effect=Exception("Service down")
        )
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "reject", "entry_id": "entry-error-rej"}

        response = client.post("/api/teams/messages", json=valid_activity)

        body = response.json()
        assert "temporarily unavailable" in body["text"].lower()


# =============================================================================
# Unknown Action Tests
# =============================================================================


class TestUnknownAction:
    """Tests for unknown card action handling."""

    def test_unknown_action_returns_error_message(
        self, client, valid_activity, mock_chat_service
    ):
        """Unknown card action should return an appropriate message."""
        valid_activity["text"] = None
        valid_activity["value"] = {"action": "unknown_action", "entry_id": "entry-123"}

        response = client.post("/api/teams/messages", json=valid_activity)

        assert response.status_code == 200
        body = response.json()
        assert "unknown" in body["text"].lower()
        mock_chat_service.process_message.assert_not_called()
