"""Chat router for AI assistant message processing and history retrieval.

Endpoints:
- POST /api/chat/message → Send a message and receive AI response (Req 6.1)
- GET  /api/chat/history → Retrieve conversation history (Req 6.7)
"""

import logging
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.engine import get_db_session
from app.schemas.chat import ChatMessage, ChatResponse
from app.services.chat_service import ChatService

logger = logging.getLogger("app.routers.chat")

router = APIRouter(prefix="/api/chat", tags=["chat"])


# Response schema for history endpoint
class ConversationMessageResponse(BaseModel):
    """Schema for a single conversation message in history response."""

    id: UUID
    user_id: UUID
    role: str
    content: str
    timestamp: datetime

    class Config:
        from_attributes = True


async def get_chat_service(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> ChatService:
    """Provide a ChatService instance for dependency injection."""
    return ChatService(db=db)


@router.post("/message", response_model=ChatResponse)
async def send_message(
    request: Request,
    body: ChatMessage,
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatResponse:
    """Send a message to the AI assistant and receive a response.

    Routes the message to the AI agent for processing within 5 seconds (Req 6.1).
    Persists both the user message and assistant response (Req 6.6).

    Requires authentication via Bearer token in Authorization header.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    response = await chat_service.process_message(
        user_id=UUID(user_id),
        message=body.message,
        source=body.source,
    )

    return response


@router.get("/history", response_model=list[ConversationMessageResponse])
async def get_history(
    request: Request,
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
    limit: int = Query(default=20, ge=1, le=20, description="Max messages to retrieve (1-20)"),
) -> list[ConversationMessageResponse]:
    """Retrieve conversation history for the authenticated user.

    Returns up to the last 20 messages ordered chronologically (oldest first) (Req 6.7).

    Requires authentication via Bearer token in Authorization header.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    messages = await chat_service.get_history(
        user_id=UUID(user_id),
        limit=limit,
    )

    return [
        ConversationMessageResponse(
            id=msg.id,
            user_id=msg.user_id,
            role=msg.role,
            content=msg.content,
            timestamp=msg.timestamp,
        )
        for msg in messages
    ]
