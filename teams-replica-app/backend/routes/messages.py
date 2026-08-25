"""Message routes - POST /api/messages."""
import os
import sys
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.chat_service import ChatService
from backend.schemas import MessageCreate, MessageResponse, ActivityCreate, ActivityResponse
from backend.auth_utils import get_current_user_id
from adapters.bot_adapter import BotAdapter

logger = logging.getLogger("teams_messages")

router = APIRouter()
bot_adapter = BotAdapter()


def parse_bot_activity_response(response: dict, channel_id: str) -> list[dict]:
    """
    Parse a BotFrameworkActivityResponse into a list of message dicts
    suitable for storage via ChatService.

    Handles:
    - Plain text responses → message_type 'text'
    - Adaptive Card attachments → message_type 'adaptive_card' with card in metadata
    - Suggestions → message_type 'adaptive_card' with generated suggestion cards
    - Follow-up field → message_type 'follow_up'
    - Unrecognized formats → message_type 'error' with generic text

    Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 5.5
    """
    messages = []

    # Guard: must be a dict with type == "message"
    if not isinstance(response, dict) or response.get("type") != "message":
        messages.append({
            "content": "Sorry, I received an unexpected response format. Please try again.",
            "message_type": "error",
            "metadata": None,
        })
        return messages

    text = response.get("text")
    attachments = response.get("attachments") or []
    suggestions = response.get("suggestions") or []
    follow_up = response.get("follow_up")

    has_content = False

    # 1. Check for Adaptive Card attachments
    adaptive_cards = [
        att for att in attachments
        if isinstance(att, dict) and att.get("contentType") == "application/vnd.microsoft.card.adaptive"
    ]

    if adaptive_cards:
        for card_att in adaptive_cards:
            messages.append({
                "content": text or "",
                "message_type": "adaptive_card",
                "metadata": {"card": card_att.get("content")},
            })
        has_content = True
    elif text:
        # 2. Plain text only (no adaptive card attachments)
        messages.append({
            "content": text,
            "message_type": "text",
            "metadata": None,
        })
        has_content = True

    # 3. Handle suggestions → generate adaptive cards with approve/reject
    if suggestions:
        for suggestion in suggestions:
            suggestion_card = _build_suggestion_card(suggestion)
            messages.append({
                "content": suggestion if isinstance(suggestion, str) else str(suggestion),
                "message_type": "adaptive_card",
                "metadata": {"card": suggestion_card},
            })
        has_content = True

    # 4. Handle follow_up field → distinct follow-up message
    if follow_up:
        messages.append({
            "content": follow_up,
            "message_type": "follow_up",
            "metadata": None,
        })
        has_content = True

    # 5. If nothing was recognized, return a generic error
    if not has_content:
        messages.append({
            "content": "Sorry, I received an unexpected response format. Please try again.",
            "message_type": "error",
            "metadata": None,
        })

    return messages


def _build_suggestion_card(suggestion) -> dict:
    """Build an Adaptive Card for a suggestion with approve/reject buttons."""
    suggestion_text = suggestion if isinstance(suggestion, str) else str(suggestion)
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {
                "type": "TextBlock",
                "text": "Suggestion",
                "weight": "Bolder",
                "size": "Medium",
            },
            {
                "type": "TextBlock",
                "text": suggestion_text,
                "wrap": True,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Approve",
                "style": "positive",
                "data": {"action": "approve", "suggestion": suggestion_text},
            },
            {
                "type": "Action.Submit",
                "title": "Reject",
                "style": "destructive",
                "data": {"action": "reject", "suggestion": suggestion_text},
            },
        ],
    }


@router.post("/messages", response_model=MessageResponse)
async def send_message(
    message: MessageCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Send a message to a channel."""
    chat_service = ChatService(db)

    msg = chat_service.send_message(
        channel_id=message.channel_id,
        sender_id=user_id,
        content=message.text,
        message_type=message.message_type,
        reply_to_id=message.reply_to_id,
        metadata=message.metadata,
    )

    # If this is a bot conversation, forward ALL messages (no @bot prefix needed)
    from database.models import Channel as ChannelModel, User
    channel = db.query(ChannelModel).filter(ChannelModel.id == message.channel_id).first()
    
    if channel and channel.channel_type == "bot":
        # Look up user email and display name from the database
        user_record = db.query(User).filter(User.id == user_id).first()
        user_email = user_record.email if user_record else ""
        user_display_name = user_record.display_name if user_record else "User"

        bot_response = await bot_adapter.forward_to_bot(
            text=message.text,
            conversation_id=message.channel_id,
            from_id=user_id,
            from_name=user_display_name,
            email=user_email,
        )

        # Parse and store the BotFrameworkActivityResponse
        if bot_response.get("status") not in ("unavailable", "error", "failed"):
            parsed_messages = parse_bot_activity_response(bot_response, message.channel_id)
            for parsed_msg in parsed_messages:
                chat_service.send_message(
                    channel_id=message.channel_id,
                    sender_id="bot-001",
                    content=parsed_msg["content"],
                    message_type=parsed_msg["message_type"],
                    reply_to_id=msg.id,
                    metadata=parsed_msg["metadata"],
                )
        else:
            # Service unavailable or error - store error message
            error_text = bot_response.get(
                "message",
                "The service is temporarily unavailable. Please try again in a few moments."
            )
            chat_service.send_message(
                channel_id=message.channel_id,
                sender_id="bot-001",
                content=error_text,
                message_type="error",
                reply_to_id=msg.id,
            )

    elif message.text.startswith("@bot") or message.text.startswith("/"):
        # Legacy behavior for non-bot-001 conversations
        from database.models import User
        user_record = db.query(User).filter(User.id == user_id).first()
        user_email = user_record.email if user_record else ""
        user_display_name = user_record.display_name if user_record else "User"

        bot_response = await bot_adapter.forward_to_bot(
            text=message.text,
            conversation_id=message.channel_id,
            from_id=user_id,
            from_name=user_display_name,
            email=user_email,
        )

        # If bot responded, save that as a message too
        if bot_response.get("status") != "unavailable":
            response_text = bot_response.get("text", bot_response.get("message", ""))
            if response_text:
                chat_service.send_message(
                    channel_id=message.channel_id,
                    sender_id="bot-001",
                    content=response_text,
                    message_type="bot_response",
                    reply_to_id=msg.id,
                    metadata=bot_response.get("attachments"),
                )

    return MessageResponse(
        id=msg.id,
        channel_id=msg.channel_id,
        sender_id=msg.sender_id,
        content=msg.content,
        message_type=msg.message_type,
        reply_to_id=msg.reply_to_id,
        message_metadata=msg.message_metadata,
        is_edited=msg.is_edited,
        created_at=msg.created_at,
        updated_at=msg.updated_at,
    )


@router.get("/messages/{channel_id}")
async def get_messages(
    channel_id: str,
    limit: int = 50,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get messages for a channel."""
    chat_service = ChatService(db)
    messages = chat_service.get_messages(channel_id=channel_id, limit=limit)

    return {
        "messages": [
            {
                "id": m.id,
                "channel_id": m.channel_id,
                "sender_id": m.sender_id,
                "content": m.content,
                "message_type": m.message_type,
                "reply_to_id": m.reply_to_id,
                "metadata": m.message_metadata,
                "is_edited": m.is_edited,
                "created_at": m.created_at.isoformat() + "Z" if m.created_at else None,
            }
            for m in messages
        ],
        "count": len(messages),
    }
