"""Conversation routes - GET /api/conversations."""
import os
import sys
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.chat_service import ChatService
from backend.schemas import ConversationResponse
from backend.auth_utils import get_current_user_id

router = APIRouter()


@router.get("/conversations", response_model=List[ConversationResponse])
async def get_conversations(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get all conversations for the current user."""
    chat_service = ChatService(db)
    conversations = chat_service.get_conversations(user_id)
    return conversations


@router.post("/conversations")
async def create_conversation(
    name: str,
    channel_type: str = "standard",
    members: List[str] = [],
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Create a new conversation/channel."""
    chat_service = ChatService(db)
    channel = chat_service.create_channel(
        name=name,
        created_by=user_id,
        channel_type=channel_type,
        members=members if members else [user_id],
    )
    return {
        "id": channel.id,
        "name": channel.name,
        "type": channel.channel_type,
        "members": channel.members,
    }
