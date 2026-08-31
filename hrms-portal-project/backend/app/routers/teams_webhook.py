"""Teams Bot webhook router for Microsoft Teams integration.

Handles Bot Framework Activity payloads from Microsoft Teams,
forwarding user messages to ChatService and returning Bot Framework
Activity responses (text or Adaptive Cards).

Endpoints:
- POST /api/teams/messages → Receive Bot Framework Activity and respond (Req 10.1, 10.5)

Requirements: 1.1, 2.2, 3.1, 4.1, 4.2, 4.3, 5.3, 5.4, 7.4
"""

import asyncio
import logging
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.exceptions import UserNotFoundError
from app.schemas.teams_integration import (
    BotFrameworkActivity,
    BotFrameworkActivityResponse,
)
from app.services.bot_conversation_service import BotConversationService
from app.services.chat_service import ChatService
from app.services.response_formatter import ResponseFormatter
from app.services.user_mapping_service import UserMappingService

logger = logging.getLogger("app.routers.teams_webhook")

router = APIRouter(prefix="/api/teams", tags=["teams"])

# Constants
MAX_MESSAGE_LENGTH = 2000
CHAT_SERVICE_TIMEOUT_SECONDS = 55


# --------------------------------------------------------------------------
# Dependencies
# --------------------------------------------------------------------------


async def get_chat_service(
    db: AsyncSession = Depends(get_db_session),
) -> ChatService:
    """Provide a ChatService instance for dependency injection."""
    return ChatService(db=db)


async def get_user_mapping_service(
    db: AsyncSession = Depends(get_db_session),
) -> UserMappingService:
    """Provide a UserMappingService instance for dependency injection."""
    return UserMappingService(db=db)


async def get_bot_conversation_service(
    db: AsyncSession = Depends(get_db_session),
) -> BotConversationService:
    """Provide a BotConversationService instance for dependency injection."""
    return BotConversationService(db=db)


async def get_response_formatter() -> ResponseFormatter:
    """Provide a ResponseFormatter instance for dependency injection."""
    return ResponseFormatter()


# --------------------------------------------------------------------------
# Endpoint
# --------------------------------------------------------------------------


@router.post("/messages", response_model=BotFrameworkActivityResponse)
async def teams_messages(
    activity: BotFrameworkActivity,
    request: Request,
    chat_service: ChatService = Depends(get_chat_service),
    user_mapping_service: UserMappingService = Depends(get_user_mapping_service),
    bot_conversation_service: BotConversationService = Depends(get_bot_conversation_service),
    response_formatter: ResponseFormatter = Depends(get_response_formatter),
) -> BotFrameworkActivityResponse:
    """Receive and process Bot Framework Activity from Microsoft Teams.

    Processes incoming messages from Teams users by:
    1. Validating the activity type (only 'message' type processed)
    2. Resolving user by email via UserMappingService (Req 2.2)
    3. Managing conversation and session via BotConversationService
    4. Extracting and validating message text (≤2000 chars) (Req 10.1)
    5. Forwarding to ChatService.process_message() with source="teams"
    6. Handling 5-second timeout on ChatService calls (Req 10.5)
    7. Formatting and returning response via ResponseFormatter (Req 7.4)

    Args:
        activity: The Bot Framework Activity JSON payload from Teams.
        chat_service: Injected ChatService instance.
        user_mapping_service: Injected UserMappingService instance.
        bot_conversation_service: Injected BotConversationService instance.
        response_formatter: Injected ResponseFormatter instance.

    Returns:
        BotFrameworkActivityResponse with the AI reply or error message.
    """
    # Handle non-message activity types (e.g., conversationUpdate, invoke)
    if activity.type != "message":
        logger.info(
            "Received non-message activity type: %s", activity.type
        )
        return BotFrameworkActivityResponse(
            type="message",
            text="",
        )

    # Extract correlation_id from request headers or generate one
    correlation_id = request.headers.get("x-correlation-id", str(uuid.uuid4()))

    # Validate email is present in the activity (Req 2.2)
    email = _extract_email(activity)
    if not email:
        raise HTTPException(
            status_code=422,
            detail="Invalid activity: email required",
        )

    # Resolve user by email (Req 2.2)
    try:
        user = await user_mapping_service.resolve_user(email)
    except UserNotFoundError:
        logger.warning(
            "User not found for email",
            extra={
                "event": "error",
                "correlation_id": correlation_id,
                "error_category": "user_not_found",
                "user_id": None,
                "email": email,
            },
        )
        raise HTTPException(
            status_code=404,
            detail={
                "error": "user_not_recognized",
                "message": f"No HRMS user found for email: {email}",
            },
        )

    # Ensure bot_users mapping is up-to-date
    teams_user_id = activity.from_field.id if activity.from_field else ""
    display_name = activity.from_field.name or "" if activity.from_field else ""
    await user_mapping_service.ensure_bot_user(
        teams_user_id=teams_user_id,
        email=email,
        display_name=display_name,
    )

    # Get or create bot conversation and session (Req 8.6)
    conversation_id = activity.conversation.id if activity.conversation else "bot-001"
    await bot_conversation_service.get_or_create_conversation(
        user_id=user.id,
        conversation_id=conversation_id,
    )

    # Handle card action submissions (approve/reject buttons) via value field (Req 5.3, 5.4)
    if activity.value is not None:
        return await _handle_card_action(
            activity=activity,
            user=user,
            chat_service=chat_service,
            bot_conversation_service=bot_conversation_service,
            response_formatter=response_formatter,
            conversation_id=conversation_id,
            correlation_id=correlation_id,
        )

    # Extract message text
    message_text = (activity.text or "").strip()

    if not message_text:
        return response_formatter.format_text_response(
            "Please send a message with text content."
        )

    # Validate message length (Req 10.1: up to 2000 chars)
    if len(message_text) > MAX_MESSAGE_LENGTH:
        return response_formatter.format_text_response(
            f"Message exceeds the maximum length of {MAX_MESSAGE_LENGTH} characters. "
            "Please shorten your message and try again."
        )

    # Store user message in bot_messages (Req 8.2)
    await bot_conversation_service.store_message(
        conversation_id=conversation_id,
        sender_type="user",
        content=message_text,
        message_format="text",
    )

    # Log agent invocation (Req 9.3)
    logger.info(
        "agent_invoked",
        extra={
            "event": "agent_invoked",
            "user_id": str(user.id),
            "message_length": len(message_text),
            "source": "teams",
            "correlation_id": correlation_id,
        },
    )

    # Forward to ChatService with 5-second timeout (Req 10.1, 10.5)
    start_time = time.perf_counter()
    try:
        response = await asyncio.wait_for(
            chat_service.process_message(
                user_id=user.id,
                message=message_text,
                source="teams",
            ),
            timeout=CHAT_SERVICE_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        end_time = time.perf_counter()
        logger.warning(
            "ChatService timed out",
            extra={
                "event": "error",
                "correlation_id": correlation_id,
                "error_category": "timeout",
                "user_id": str(user.id),
                "processing_duration_ms": int((end_time - start_time) * 1000),
            },
        )
        return response_formatter.format_text_response(
            "The service is temporarily unavailable. "
            "Please try again in a few moments."
        )
    except Exception as exc:
        end_time = time.perf_counter()
        logger.error(
            "ChatService unavailable",
            extra={
                "event": "error",
                "correlation_id": correlation_id,
                "error_category": "service_error",
                "user_id": str(user.id),
                "error_detail": str(exc),
                "processing_duration_ms": int((end_time - start_time) * 1000),
            },
            exc_info=True,
        )
        return response_formatter.format_text_response(
            "The service is temporarily unavailable. "
            "Please try again in a few moments."
        )
    end_time = time.perf_counter()

    # Determine response type for logging (Req 9.5)
    if response.suggestions:
        response_type = "suggestion"
    elif hasattr(response, "follow_up") and response.follow_up:
        response_type = "follow_up"
    else:
        response_type = "text"

    # Log response returned (Req 9.5)
    logger.info(
        "response_returned",
        extra={
            "event": "response_returned",
            "response_type": response_type,
            "response_length": len(response.reply or ""),
            "processing_duration_ms": int((end_time - start_time) * 1000),
            "correlation_id": correlation_id,
            "user_id": str(user.id),
        },
    )

    # Format and return response (Req 4.1, 4.2, 4.3, 7.4)
    formatted_response = _format_chat_response(response, response_formatter)

    # Store bot response in bot_messages
    bot_content = response.reply or ""
    message_format = "text"
    if response.suggestions:
        message_format = "suggestion"
    await bot_conversation_service.store_message(
        conversation_id=conversation_id,
        sender_type="bot",
        content=bot_content,
        message_format=message_format,
    )

    return formatted_response


# --------------------------------------------------------------------------
# Helper functions
# --------------------------------------------------------------------------


def _extract_email(activity: BotFrameworkActivity) -> str | None:
    """Extract email from the Bot Framework Activity 'from' field.

    Args:
        activity: The incoming Bot Framework Activity.

    Returns:
        The email string if present, None otherwise.
    """
    if activity.from_field and activity.from_field.email:
        return activity.from_field.email
    return None


def _format_chat_response(
    response, response_formatter: ResponseFormatter
) -> BotFrameworkActivityResponse:
    """Format a ChatService response using the ResponseFormatter.

    Dispatches to the appropriate formatting method based on the
    response content (suggestions, follow_up, or plain text).

    Args:
        response: The ChatResponse from ChatService.
        response_formatter: The ResponseFormatter instance.

    Returns:
        BotFrameworkActivityResponse formatted appropriately.
    """
    # If there are suggestions, render as Adaptive Cards (Req 4.3)
    if response.suggestions:
        return response_formatter.format_suggestions_response(response.suggestions)

    # If there's a follow-up prompt (Req 4.4)
    if response.follow_up:
        return response_formatter.format_follow_up_response(
            text=response.reply,
            follow_up=response.follow_up,
        )

    # Plain text reply (Req 4.1)
    return response_formatter.format_text_response(response.reply)


async def _handle_card_action(
    activity: BotFrameworkActivity,
    user,
    chat_service: ChatService,
    bot_conversation_service: BotConversationService,
    response_formatter: ResponseFormatter,
    conversation_id: str,
    correlation_id: str,
) -> BotFrameworkActivityResponse:
    """Handle Adaptive Card action submissions (approve/reject buttons).

    Processes approve/reject actions from Adaptive Card Action.Submit buttons:
    - Approve (Req 5.3): sends confirmation to ChatService → persists entry → success ack
    - Reject (Req 5.4): notifies ChatService to discard → rejection ack

    Args:
        activity: The Bot Framework Activity with action data in 'value'.
        user: The resolved HRMS User.
        chat_service: Injected ChatService instance.
        bot_conversation_service: Injected BotConversationService instance.
        response_formatter: Injected ResponseFormatter instance.
        conversation_id: The Teams conversation ID.

    Returns:
        BotFrameworkActivityResponse acknowledging the action.
    """
    value = activity.value or {}
    action = value.get("action", "")
    entry_id = value.get("entry_id", "")

    if action == "approve":
        # Req 5.3: Send confirmation to ChatService → persist entry → display success
        try:
            # If no entry_id, this is from the autonomous pipeline — use "approve timesheet"
            if entry_id:
                message = f"confirm approve entry {entry_id}"
            else:
                message = "approve timesheet"

            # Store the action message
            await bot_conversation_service.store_message(
                conversation_id=conversation_id,
                sender_type="user",
                content=message,
                message_format="text",
            )

            response = await asyncio.wait_for(
                chat_service.process_message(
                    user_id=user.id,
                    message=message,
                    source="teams",
                ),
                timeout=CHAT_SERVICE_TIMEOUT_SECONDS,
            )
            success_text = response.reply or (
                "✓ Entry approved and saved successfully. "
                "Your timesheet entry has been persisted."
            )

            # Store the bot response
            await bot_conversation_service.store_message(
                conversation_id=conversation_id,
                sender_type="bot",
                content=success_text,
                message_format="text",
            )

            return response_formatter.format_text_response(success_text)
        except asyncio.TimeoutError:
            logger.warning(
                "ChatService timed out processing approve action",
                extra={
                    "event": "error",
                    "correlation_id": correlation_id,
                    "error_category": "timeout",
                    "user_id": str(user.id),
                    "action": "approve",
                    "entry_id": entry_id,
                },
            )
            return response_formatter.format_text_response(
                "The service is temporarily unavailable. "
                "Please try again in a few moments."
            )
        except Exception as exc:
            logger.error(
                "Failed to process approve action",
                extra={
                    "event": "error",
                    "correlation_id": correlation_id,
                    "error_category": "service_error",
                    "user_id": str(user.id),
                    "action": "approve",
                    "entry_id": entry_id,
                    "error_detail": str(exc),
                },
                exc_info=True,
            )
            return response_formatter.format_text_response(
                "The service is temporarily unavailable. "
                "Please try again in a few moments."
            )

    elif action == "reject":
        # Req 5.4: Notify ChatService to discard → display rejection acknowledgment
        try:
            if entry_id:
                message = f"reject entry {entry_id}"
            else:
                message = "reject timesheet"

            # Store the action message
            await bot_conversation_service.store_message(
                conversation_id=conversation_id,
                sender_type="user",
                content=message,
                message_format="text",
            )

            response = await asyncio.wait_for(
                chat_service.process_message(
                    user_id=user.id,
                    message=message,
                    source="teams",
                ),
                timeout=CHAT_SERVICE_TIMEOUT_SECONDS,
            )
            rejection_text = response.reply or (
                "✗ Entry rejected. The suggestion has been discarded."
            )

            # Store the bot response
            await bot_conversation_service.store_message(
                conversation_id=conversation_id,
                sender_type="bot",
                content=rejection_text,
                message_format="text",
            )

            return response_formatter.format_text_response(rejection_text)
        except asyncio.TimeoutError:
            logger.warning(
                "ChatService timed out processing reject action",
                extra={
                    "event": "error",
                    "correlation_id": correlation_id,
                    "error_category": "timeout",
                    "user_id": str(user.id),
                    "action": "reject",
                    "entry_id": entry_id,
                },
            )
            return response_formatter.format_text_response(
                "The service is temporarily unavailable. "
                "Please try again in a few moments."
            )
        except Exception as exc:
            logger.error(
                "Failed to process reject action",
                extra={
                    "event": "error",
                    "correlation_id": correlation_id,
                    "error_category": "service_error",
                    "user_id": str(user.id),
                    "action": "reject",
                    "entry_id": entry_id,
                    "error_detail": str(exc),
                },
                exc_info=True,
            )
            return response_formatter.format_text_response(
                "The service is temporarily unavailable. "
                "Please try again in a few moments."
            )

    else:
        return response_formatter.format_text_response("Unknown action received.")
