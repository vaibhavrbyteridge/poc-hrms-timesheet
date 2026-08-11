"""
Bot Service Simulation.
Receives messages, processes them, and can forward to an external bot app.
Supports Adaptive Cards, forms, buttons, and confirmations.
"""
import os
import sys
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adapters.bot_adapter import BotAdapter

# Configure structured logging
logger = logging.getLogger("bot_service")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

app = FastAPI(
    title="Bot Service Simulation",
    description="Simulates Microsoft Bot Framework for local development",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
EXTERNAL_BOT_URL = os.getenv("EXTERNAL_BOT_URL", "http://localhost:8080/api/teams/messages")

# Initialize BotAdapter for forwarding bot-001 messages
bot_adapter = BotAdapter(bot_endpoint=EXTERNAL_BOT_URL) if EXTERNAL_BOT_URL else None


class IncomingActivity(BaseModel):
    type: str = "message"
    id: Optional[str] = None
    channel_id: str = "msteams"
    from_account: Optional[dict] = None
    conversation: Optional[dict] = None
    recipient: Optional[dict] = None
    text: Optional[str] = None
    value: Optional[dict] = None
    attachments: Optional[list] = None
    channel_data: Optional[dict] = None
    service_url: Optional[str] = None


class ProactiveMessage(BaseModel):
    """Model for proactive messages received from HRMS Notification Service."""
    user_id: str
    conversation_id: str = "bot-001"
    notification_type: str  # reminder, alert, follow_up
    text: str
    attachments: Optional[list] = None


# In-memory store for proactive messages (delivered to users via their conversations)
proactive_messages_store: list[dict] = []


# Built-in bot commands
BOT_COMMANDS = {
    "/help": "Available commands:\n- /help - Show this help\n- /status - Check system status\n- /card - Show a sample Adaptive Card\n- /confirm - Show a confirmation dialog\n- /form - Show a sample form",
    "/status": "All systems operational. Bot Service v1.0.0 running locally.",
}


def _create_help_card() -> dict:
    """Create an Adaptive Card with help information."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Teams Bot Help",
                "weight": "Bolder",
                "size": "Large",
            },
            {
                "type": "TextBlock",
                "text": "I can help you with various tasks. Try these commands:",
                "wrap": True,
            },
            {
                "type": "FactSet",
                "facts": [
                    {"title": "/help", "value": "Show available commands"},
                    {"title": "/status", "value": "System status check"},
                    {"title": "/card", "value": "Sample Adaptive Card"},
                    {"title": "/confirm", "value": "Confirmation dialog"},
                    {"title": "/form", "value": "Sample input form"},
                ],
            },
        ],
    }


def _create_sample_card() -> dict:
    """Create a sample Adaptive Card with buttons."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Sample Adaptive Card",
                "weight": "Bolder",
                "size": "Medium",
            },
            {
                "type": "TextBlock",
                "text": "This is a sample card with action buttons. Click a button to interact.",
                "wrap": True,
            },
            {
                "type": "Image",
                "url": "https://via.placeholder.com/300x100?text=Teams+Bot",
                "size": "Stretch",
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Approve",
                "data": {"action": "approve", "id": "sample-001"},
            },
            {
                "type": "Action.Submit",
                "title": "Reject",
                "data": {"action": "reject", "id": "sample-001"},
            },
            {
                "type": "Action.OpenUrl",
                "title": "Learn More",
                "url": "http://localhost:3000",
            },
        ],
    }


def _create_confirmation_card() -> dict:
    """Create a confirmation Adaptive Card."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "⚠️ Confirmation Required",
                "weight": "Bolder",
                "size": "Medium",
                "color": "Warning",
            },
            {
                "type": "TextBlock",
                "text": "Are you sure you want to proceed with this action?",
                "wrap": True,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Yes, Confirm",
                "style": "positive",
                "data": {"action": "confirmed", "confirmation_id": str(uuid.uuid4())},
            },
            {
                "type": "Action.Submit",
                "title": "Cancel",
                "style": "destructive",
                "data": {"action": "cancelled"},
            },
        ],
    }


def _create_form_card() -> dict:
    """Create a form Adaptive Card with inputs."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Feedback Form",
                "weight": "Bolder",
                "size": "Medium",
            },
            {
                "type": "Input.Text",
                "id": "name",
                "label": "Your Name",
                "placeholder": "Enter your name",
                "isRequired": True,
            },
            {
                "type": "Input.Text",
                "id": "feedback",
                "label": "Feedback",
                "placeholder": "Share your thoughts...",
                "isMultiline": True,
                "isRequired": True,
            },
            {
                "type": "Input.ChoiceSet",
                "id": "rating",
                "label": "Rating",
                "choices": [
                    {"title": "Excellent", "value": "5"},
                    {"title": "Good", "value": "4"},
                    {"title": "Average", "value": "3"},
                    {"title": "Poor", "value": "2"},
                    {"title": "Very Poor", "value": "1"},
                ],
                "value": "4",
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Submit Feedback",
                "data": {"action": "submit_feedback"},
            },
        ],
    }


async def _process_message(activity: IncomingActivity) -> dict:
    """Process an incoming message and generate a response."""
    text = (activity.text or "").strip()
    conversation_id = activity.conversation.get("id", "unknown") if activity.conversation else "unknown"
    from_account = activity.from_account or {}
    user_id = from_account.get("id", "unknown")
    email = from_account.get("email", "")

    # Structured logging: message_received event (Req 9.1)
    logger.info(
        "message_received",
        extra={
            "event": "message_received",
            "user_id": user_id,
            "conversation_id": conversation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    # Primary routing: If conversation is bot-001, forward ALL messages unconditionally (Req 1.1, 1.2)
    if conversation_id == "bot-001" and bot_adapter:
        from_name = from_account.get("name", "Unknown User")
        from_id = user_id

        try:
            result = await bot_adapter.forward_to_bot(
                text=text,
                conversation_id=conversation_id,
                from_id=from_id,
                from_name=from_name,
                email=email,
                value=activity.value,
            )

            # Structured logging: activity_forwarded event (Req 9.2)
            logger.info(
                "activity_forwarded",
                extra={
                    "event": "activity_forwarded",
                    "target_url": EXTERNAL_BOT_URL,
                    "activity_type": "message",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            # Check if the adapter returned an error status
            if result.get("status") == "unavailable":
                return {
                    "type": "message",
                    "text": "The service is temporarily unavailable. Please try again in a few moments.",
                    "conversation": {"id": conversation_id},
                    "from": {"id": "bot-001", "name": "Teams Bot"},
                }

            if result.get("status") == "error":
                return {
                    "type": "message",
                    "text": "The service is temporarily unavailable. Please try again in a few moments.",
                    "conversation": {"id": conversation_id},
                    "from": {"id": "bot-001", "name": "Teams Bot"},
                }

            return result
        except Exception as e:
            logger.error(
                "forward_failed",
                extra={
                    "event": "forward_failed",
                    "error": str(e),
                    "conversation_id": conversation_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
            # Error handling for unreachable HRMS (Req 1.4)
            return {
                "type": "message",
                "text": "The service is temporarily unavailable. Please try again in a few moments.",
                "conversation": {"id": conversation_id},
                "from": {"id": "bot-001", "name": "Teams Bot"},
            }

    # Check for built-in commands (only for non-bot-001 conversations)
    if text.lower() in BOT_COMMANDS:
        return {
            "type": "message",
            "text": BOT_COMMANDS[text.lower()],
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }

    # Special card commands
    if text.lower() == "/card":
        return {
            "type": "message",
            "text": "",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": _create_sample_card(),
                }
            ],
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }

    if text.lower() == "/confirm":
        return {
            "type": "message",
            "text": "",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": _create_confirmation_card(),
                }
            ],
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }

    if text.lower() == "/form":
        return {
            "type": "message",
            "text": "",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": _create_form_card(),
                }
            ],
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }

    # Try forwarding to external bot if configured (legacy behavior for non-bot-001 conversations)
    if EXTERNAL_BOT_URL:
        try:
            # Forward using standard Bot Framework Activity format
            external_payload = {
                "type": "message",
                "channelId": "msteams",
                "from": activity.from_account or {"id": "unknown", "name": "Unknown User"},
                "conversation": activity.conversation or {"id": conversation_id},
                "text": text,
                "serviceUrl": "http://localhost:8003",
            }
            # Add aadObjectId for user identification
            if external_payload["from"] and "id" in external_payload["from"]:
                external_payload["from"]["aadObjectId"] = external_payload["from"]["id"]
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    EXTERNAL_BOT_URL,
                    json=external_payload,
                )
                if response.status_code in (200, 201):
                    return response.json()
        except Exception as e:
            # Fall back to local echo if external bot is unreachable
            pass

    # Default echo response
    return {
        "type": "message",
        "text": f"I received your message: \"{text}\". Type /help to see available commands.",
        "conversation": {"id": conversation_id},
        "from": {"id": "bot-001", "name": "Teams Bot"},
    }


async def _process_invoke(activity: IncomingActivity) -> dict:
    """Process an invoke activity (adaptive card action)."""
    value = activity.value or {}
    action = value.get("action", "unknown")
    conversation_id = activity.conversation.get("id", "unknown") if activity.conversation else "unknown"

    if action == "approve":
        return {
            "type": "message",
            "text": "✅ Action approved successfully!",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }
    elif action == "reject":
        return {
            "type": "message",
            "text": "❌ Action rejected.",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }
    elif action == "confirmed":
        return {
            "type": "message",
            "text": "✅ Confirmed! Processing your request...",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }
    elif action == "cancelled":
        return {
            "type": "message",
            "text": "Operation cancelled.",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }
    elif action == "submit_feedback":
        name = value.get("name", "Anonymous")
        feedback = value.get("feedback", "No feedback")
        rating = value.get("rating", "N/A")
        return {
            "type": "message",
            "text": f"📝 Thank you {name}! Feedback received (rating: {rating}/5): \"{feedback}\"",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }
    else:
        return {
            "type": "message",
            "text": f"Received action: {action}",
            "conversation": {"id": conversation_id},
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }


@app.get("/")
async def root():
    return {"service": "Bot Service", "version": "1.0.0", "status": "running"}


@app.post("/api/messages")
async def receive_activity(activity: IncomingActivity):
    """
    Main bot endpoint - receives activities from Teams simulator.
    Processes messages and invoke activities.
    """
    if activity.type == "message":
        response = await _process_message(activity)
        return response

    elif activity.type == "invoke":
        response = await _process_invoke(activity)
        return response

    elif activity.type == "typing":
        return {"type": "typing", "status": "acknowledged"}

    elif activity.type == "conversationUpdate":
        return {
            "type": "message",
            "text": "Welcome! I'm your Teams Bot assistant. Type /help to get started.",
            "from": {"id": "bot-001", "name": "Teams Bot"},
        }

    return {"type": activity.type, "status": "acknowledged"}


@app.post("/api/proactive")
async def receive_proactive(message: ProactiveMessage):
    """
    Receives proactive messages from HRMS Notification Service.
    Delivers them to the target user's bot-001 conversation.
    (Req 6.3)
    """
    logger.info(
        "proactive_message_received",
        extra={
            "event": "proactive_message_received",
            "user_id": message.user_id,
            "conversation_id": message.conversation_id,
            "notification_type": message.notification_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    # Build the proactive message delivery payload
    delivered_message = {
        "id": str(uuid.uuid4()),
        "type": "message",
        "text": message.text,
        "conversation": {"id": message.conversation_id},
        "from": {"id": "bot-001", "name": "Teams Bot"},
        "recipient": {"id": message.user_id},
        "notification_type": message.notification_type,
        "attachments": message.attachments,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Store the proactive message for delivery to the user's conversation
    proactive_messages_store.append(delivered_message)

    logger.info(
        "proactive_message_delivered",
        extra={
            "event": "proactive_message_delivered",
            "user_id": message.user_id,
            "conversation_id": message.conversation_id,
            "message_id": delivered_message["id"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    return {
        "status": "delivered",
        "message_id": delivered_message["id"],
        "conversation_id": message.conversation_id,
    }


@app.get("/api/proactive/{user_id}")
async def get_proactive_messages(user_id: str):
    """
    Retrieve pending proactive messages for a user.
    Used by the frontend to poll for notifications.
    """
    user_messages = [
        msg for msg in proactive_messages_store
        if msg.get("recipient", {}).get("id") == user_id
    ]
    # Clear delivered messages from the store
    proactive_messages_store[:] = [
        msg for msg in proactive_messages_store
        if msg.get("recipient", {}).get("id") != user_id
    ]
    return {"messages": user_messages, "count": len(user_messages)}


@app.get("/health")
async def health():
    return {"status": "healthy", "bot_endpoint": EXTERNAL_BOT_URL}
