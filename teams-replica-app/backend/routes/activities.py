"""Activities routes - POST /api/activities (Bot Framework protocol)."""
import os
import sys
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.chat_service import ChatService
from backend.schemas import ActivityCreate, ActivityResponse
from backend.routes.messages import parse_bot_activity_response
from adapters.teams_adapter import TeamsAdapter

logger = logging.getLogger("teams_activities")

router = APIRouter()
teams_adapter = TeamsAdapter()


@router.post("/activities", response_model=ActivityResponse)
async def post_activity(
    activity: ActivityCreate,
    db: Session = Depends(get_db),
):
    """
    Receive Bot Framework-style activity.
    This endpoint accepts activities in Bot Framework schema format.
    """
    activity_id = activity.id or str(uuid.uuid4())

    if activity.type == "message":
        # Process message activity
        chat_service = ChatService(db)
        sender_id = activity.from_account.id if activity.from_account else "unknown"
        conversation_id = activity.conversation.id if activity.conversation else "channel-general"

        # Determine message type
        message_type = "text"
        metadata = None
        if activity.attachments:
            for att in activity.attachments:
                if att.get("contentType") == "application/vnd.microsoft.card.adaptive":
                    message_type = "adaptive_card"
                    metadata = {"card": att.get("content")}
                    break

        msg = chat_service.send_message(
            channel_id=conversation_id,
            sender_id=sender_id,
            content=activity.text or "",
            message_type=message_type,
            metadata=metadata,
        )

        return ActivityResponse(id=msg.id, type="message", status="accepted")

    elif activity.type == "typing":
        # Typing indicator - just acknowledge
        return ActivityResponse(id=activity_id, type="typing", status="accepted")

    elif activity.type == "invoke":
        # Adaptive card action or other invoke
        conversation_id = activity.conversation.id if activity.conversation else "channel-general"
        from_id = activity.from_account.id if activity.from_account else "unknown"
        email = ""

        # If this is a bot-001 card action, forward via BotAdapter
        if conversation_id == "bot-001" and activity.value:
            from adapters.bot_adapter import BotAdapter
            bot_adapter = BotAdapter()
            action_type = activity.value.get("action", "")
            entry_id = activity.value.get("entry_id", "")

            if action_type in ("approve", "reject"):
                # Forward card action to HRMS backend
                # Look up user email from database for proper user resolution
                from database.models import User
                user_record = db.query(User).filter(User.id == from_id).first()
                user_email = user_record.email if user_record else ""

                if entry_id:
                    # Legacy flow: forward as card action with entry_id
                    result = await bot_adapter.forward_card_action(
                        action=action_type,
                        entry_id=entry_id,
                        conversation_id=conversation_id,
                        from_id=from_id,
                        email=user_email,
                    )
                else:
                    # Autonomous pipeline flow: forward as a text message
                    # describing the action (e.g., "approve timesheet")
                    user_display_name = user_record.display_name if user_record else "User"
                    action_text = f"{action_type} timesheet"
                    result = await bot_adapter.forward_to_bot(
                        text=action_text,
                        conversation_id=conversation_id,
                        from_id=from_id,
                        from_name=user_display_name,
                        email=user_email,
                    )

                # Parse and store the HRMS response
                if result.get("status") not in ("unavailable", "error", "failed"):
                    chat_service = ChatService(db)
                    parsed_messages = parse_bot_activity_response(result, conversation_id)
                    for parsed_msg in parsed_messages:
                        chat_service.send_message(
                            channel_id=conversation_id,
                            sender_id="bot-001",
                            content=parsed_msg["content"],
                            message_type=parsed_msg["message_type"],
                            metadata=parsed_msg["metadata"],
                        )
                else:
                    # Store error response
                    chat_service = ChatService(db)
                    error_text = result.get(
                        "message",
                        "The service is temporarily unavailable. Please try again."
                    )
                    chat_service.send_message(
                        channel_id=conversation_id,
                        sender_id="bot-001",
                        content=error_text,
                        message_type="error",
                    )
            elif action_type in ("edit", "cancel"):
                # Handle edit/cancel actions from autonomous pipeline
                from database.models import User
                user_record = db.query(User).filter(User.id == from_id).first()
                user_email = user_record.email if user_record else ""
                user_display_name = user_record.display_name if user_record else "User"
                action_text = f"{action_type} timesheet"
                result = await bot_adapter.forward_to_bot(
                    text=action_text,
                    conversation_id=conversation_id,
                    from_id=from_id,
                    from_name=user_display_name,
                    email=user_email,
                )
                if result.get("status") not in ("unavailable", "error", "failed"):
                    chat_service = ChatService(db)
                    parsed_messages = parse_bot_activity_response(result, conversation_id)
                    for parsed_msg in parsed_messages:
                        chat_service.send_message(
                            channel_id=conversation_id,
                            sender_id="bot-001",
                            content=parsed_msg["content"],
                            message_type=parsed_msg["message_type"],
                            metadata=parsed_msg["metadata"],
                        )
            else:
                # Generic invoke forward
                result = await teams_adapter.handle_incoming_activity(activity.model_dump())

        else:
            result = await teams_adapter.handle_incoming_activity(activity.model_dump())

        return ActivityResponse(id=activity_id, type="invoke", status="accepted")

    elif activity.type == "conversationUpdate":
        # Member added/removed
        return ActivityResponse(id=activity_id, type="conversationUpdate", status="accepted")

    else:
        return ActivityResponse(id=activity_id, type=activity.type, status="ignored")
