"""Pydantic schemas for request/response validation."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr


# --- Auth ---
class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600
    refresh_token: Optional[str] = None
    user: Optional[dict] = None


# --- Messages ---
class MessageCreate(BaseModel):
    channel_id: str
    text: str
    message_type: str = "text"
    reply_to_id: Optional[str] = None
    metadata: Optional[dict] = None


class MessageResponse(BaseModel):
    id: str
    channel_id: str
    sender_id: str
    sender_name: Optional[str] = None
    content: str
    message_type: str
    reply_to_id: Optional[str] = None
    message_metadata: Optional[dict] = None
    is_edited: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# --- Activities (Bot Framework) ---
class BotAccount(BaseModel):
    id: str
    name: Optional[str] = None
    role: Optional[str] = None


class ConversationAccount(BaseModel):
    id: str
    conversation_type: Optional[str] = None
    name: Optional[str] = None


class ActivityCreate(BaseModel):
    """Bot Framework Activity schema."""
    type: str = "message"
    id: Optional[str] = None
    timestamp: Optional[str] = None
    channel_id: str = "msteams"
    from_account: Optional[BotAccount] = None
    conversation: Optional[ConversationAccount] = None
    recipient: Optional[BotAccount] = None
    text: Optional[str] = None
    value: Optional[dict] = None
    attachments: Optional[List[dict]] = None
    entities: Optional[List[dict]] = None
    channel_data: Optional[dict] = None
    service_url: Optional[str] = None


class ActivityResponse(BaseModel):
    id: str
    type: str
    status: str = "accepted"


# --- Notifications ---
class NotificationCreate(BaseModel):
    user_id: str
    title: str
    body: Optional[str] = None
    notification_type: str = "info"
    source: Optional[str] = None
    reference_id: Optional[str] = None


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    title: str
    body: Optional[str] = None
    notification_type: str
    source: Optional[str] = None
    reference_id: Optional[str] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


# --- Conversations ---
class ConversationResponse(BaseModel):
    id: str
    name: str
    type: str
    description: Optional[str] = None
    last_message: Optional[dict] = None
    members: List[str] = []


# --- Users ---
class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    avatar_url: Optional[str] = None
    status: str
    role: str
    job_title: Optional[str] = None
    department: Optional[str] = None

    class Config:
        from_attributes = True


class UserStatusUpdate(BaseModel):
    status: str  # available, busy, away, offline


# --- Calendar ---
class CalendarEventCreate(BaseModel):
    title: str
    start_time: datetime
    end_time: datetime
    description: Optional[str] = None
    location: Optional[str] = None
    is_all_day: bool = False
    is_online_meeting: bool = False
    attendees: List[str] = []


class CalendarEventResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    location: Optional[str] = None
    start_time: datetime
    end_time: datetime
    is_all_day: bool
    is_online_meeting: bool
    attendees: List[str] = []
    status: str

    class Config:
        from_attributes = True


# --- Meetings ---
class MeetingCreate(BaseModel):
    title: str
    start_time: datetime
    end_time: datetime
    description: Optional[str] = None
    attendees: List[str] = []
    is_recurring: bool = False
