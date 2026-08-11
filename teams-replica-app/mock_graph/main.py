"""
Mock Microsoft Graph API Service.
Simulates Graph API endpoints for user profiles, calendar, chats, and messaging.
"""
import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from jose import jwt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import get_db, init_db, SessionLocal
from database.models import User, Channel, Message, CalendarEvent, Meeting

app = FastAPI(
    title="Mock Microsoft Graph API",
    description="Simulates Microsoft Graph API endpoints",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JWT_SECRET = os.getenv("JWT_SECRET", "local-dev-secret-key")
JWT_ALGORITHM = "HS256"


def _get_user_from_token(authorization: Optional[str]) -> dict:
    """Extract user info from the authorization header."""
    if not authorization:
        # Default user for development
        return {"id": "user-001", "email": "vaibhavr@byteridge.com", "name": "Vaibhav Satish Rokde"}

    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "id": payload.get("sub", "user-001"),
            "email": payload.get("email", "vaibhavr@byteridge.com"),
            "name": payload.get("name", "Vaibhav Satish Rokde"),
        }
    except Exception:
        return {"id": "user-001", "email": "vaibhavr@byteridge.com", "name": "Vaibhav Satish Rokde"}


@app.on_event("startup")
async def startup():
    os.makedirs("./data", exist_ok=True)
    init_db()


@app.get("/")
async def root():
    return {"service": "Mock Graph API", "version": "1.0.0", "status": "running"}


# --- /me endpoints ---

@app.get("/me")
async def get_me(authorization: Optional[str] = Header(None)):
    """GET /me - Get current user profile."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_info["id"]).first()
        if not user:
            return {
                "id": user_info["id"],
                "displayName": user_info["name"],
                "mail": user_info["email"],
                "userPrincipalName": user_info["email"],
                "jobTitle": None,
                "department": None,
                "officeLocation": None,
            }

        return {
            "id": user.id,
            "displayName": user.display_name,
            "mail": user.email,
            "userPrincipalName": user.email,
            "jobTitle": user.job_title,
            "department": user.department,
            "officeLocation": None,
            "businessPhones": [],
            "mobilePhone": None,
            "preferredLanguage": "en-US",
        }
    finally:
        db.close()


@app.get("/me/events")
async def get_my_events(
    authorization: Optional[str] = Header(None),
    top: int = Query(default=10, alias="$top"),
):
    """GET /me/events - Get user's calendar events."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        events = (
            db.query(CalendarEvent)
            .filter(CalendarEvent.user_id == user_info["id"])
            .filter(CalendarEvent.status != "cancelled")
            .order_by(CalendarEvent.start_time.asc())
            .limit(top)
            .all()
        )

        return {
            "value": [
                {
                    "id": e.id,
                    "subject": e.title,
                    "bodyPreview": e.description or "",
                    "start": {"dateTime": e.start_time.isoformat(), "timeZone": "UTC"},
                    "end": {"dateTime": e.end_time.isoformat(), "timeZone": "UTC"},
                    "location": {"displayName": e.location or ""},
                    "isAllDay": e.is_all_day,
                    "isOnlineMeeting": e.is_online_meeting,
                    "attendees": [
                        {"emailAddress": {"address": aid}} for aid in (e.attendees or [])
                    ],
                    "organizer": {"emailAddress": {"address": user_info["email"]}},
                }
                for e in events
            ],
            "@odata.count": len(events),
        }
    finally:
        db.close()


@app.get("/me/chats")
async def get_my_chats(authorization: Optional[str] = Header(None)):
    """GET /me/chats - Get user's chat conversations."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        channels = db.query(Channel).all()
        user_channels = [c for c in channels if user_info["id"] in (c.members or [])]

        return {
            "value": [
                {
                    "id": c.id,
                    "topic": c.name,
                    "chatType": "group" if c.channel_type == "standard" else "oneOnOne",
                    "createdDateTime": c.created_at.isoformat() if c.created_at else None,
                    "lastUpdatedDateTime": c.updated_at.isoformat() if c.updated_at else None,
                    "members": [
                        {"userId": mid, "@odata.type": "#microsoft.graph.aadUserConversationMember"}
                        for mid in (c.members or [])
                    ],
                }
                for c in user_channels
            ],
            "@odata.count": len(user_channels),
        }
    finally:
        db.close()


@app.get("/me/messages")
async def get_my_messages(
    authorization: Optional[str] = Header(None),
    chat_id: Optional[str] = Query(default=None, alias="chatId"),
):
    """GET /me/messages - Get user's messages."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        query = db.query(Message).filter(Message.is_deleted == False)

        if chat_id:
            query = query.filter(Message.channel_id == chat_id)
        else:
            # Get messages from all user's channels
            channels = db.query(Channel).all()
            user_channel_ids = [c.id for c in channels if user_info["id"] in (c.members or [])]
            query = query.filter(Message.channel_id.in_(user_channel_ids))

        messages = query.order_by(Message.created_at.desc()).limit(50).all()

        return {
            "value": [
                {
                    "id": m.id,
                    "body": {"contentType": "text", "content": m.content},
                    "from": {
                        "user": {"id": m.sender_id, "displayName": m.sender_id}
                    },
                    "chatId": m.channel_id,
                    "createdDateTime": m.created_at.isoformat() if m.created_at else None,
                    "messageType": m.message_type,
                }
                for m in messages
            ],
            "@odata.count": len(messages),
        }
    finally:
        db.close()


@app.get("/me/calendar")
async def get_my_calendar(
    authorization: Optional[str] = Header(None),
    start_date_time: Optional[str] = Query(default=None, alias="startDateTime"),
    end_date_time: Optional[str] = Query(default=None, alias="endDateTime"),
):
    """GET /me/calendar - Get calendar view."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        query = (
            db.query(CalendarEvent)
            .filter(CalendarEvent.user_id == user_info["id"])
            .filter(CalendarEvent.status != "cancelled")
        )

        if start_date_time:
            try:
                start = datetime.fromisoformat(start_date_time.replace("Z", "+00:00"))
                query = query.filter(CalendarEvent.end_time >= start)
            except ValueError:
                pass

        if end_date_time:
            try:
                end = datetime.fromisoformat(end_date_time.replace("Z", "+00:00"))
                query = query.filter(CalendarEvent.start_time <= end)
            except ValueError:
                pass

        events = query.order_by(CalendarEvent.start_time.asc()).all()

        return {
            "value": [
                {
                    "id": e.id,
                    "subject": e.title,
                    "body": {"contentType": "text", "content": e.description or ""},
                    "start": {"dateTime": e.start_time.isoformat(), "timeZone": "UTC"},
                    "end": {"dateTime": e.end_time.isoformat(), "timeZone": "UTC"},
                    "location": {"displayName": e.location or ""},
                    "isAllDay": e.is_all_day,
                    "isOnlineMeeting": e.is_online_meeting,
                    "status": e.status,
                }
                for e in events
            ],
        }
    finally:
        db.close()


class SendMessageRequest(BaseModel):
    chatId: str
    body: dict


@app.post("/me/sendMessage")
async def send_message(
    request: SendMessageRequest,
    authorization: Optional[str] = Header(None),
):
    """POST /me/sendMessage - Send a message to a chat."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        content = request.body.get("content", "")

        message = Message(
            id=str(uuid.uuid4()),
            channel_id=request.chatId,
            sender_id=user_info["id"],
            content=content,
            message_type="text",
        )
        db.add(message)
        db.commit()
        db.refresh(message)

        return {
            "id": message.id,
            "body": {"contentType": "text", "content": content},
            "from": {"user": {"id": user_info["id"], "displayName": user_info["name"]}},
            "chatId": request.chatId,
            "createdDateTime": message.created_at.isoformat() if message.created_at else None,
        }
    finally:
        db.close()


@app.get("/users/{user_id}")
async def get_user(user_id: str, authorization: Optional[str] = Header(None)):
    """GET /users/{id} - Get user by ID."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        return {
            "id": user.id,
            "displayName": user.display_name,
            "mail": user.email,
            "userPrincipalName": user.email,
            "jobTitle": user.job_title,
            "department": user.department,
        }
    finally:
        db.close()


class CreateEventRequest(BaseModel):
    subject: str
    start: dict
    end: dict
    attendees: list = []
    isOnlineMeeting: bool = False


@app.post("/me/events")
async def create_event(
    request: CreateEventRequest,
    authorization: Optional[str] = Header(None),
):
    """POST /me/events - Create a calendar event."""
    user_info = _get_user_from_token(authorization)

    db = SessionLocal()
    try:
        start_time = datetime.fromisoformat(request.start.get("dateTime", datetime.utcnow().isoformat()))
        end_time = datetime.fromisoformat(request.end.get("dateTime", (datetime.utcnow() + timedelta(hours=1)).isoformat()))

        event = CalendarEvent(
            id=str(uuid.uuid4()),
            user_id=user_info["id"],
            title=request.subject,
            start_time=start_time,
            end_time=end_time,
            is_online_meeting=request.isOnlineMeeting,
            attendees=[a.get("emailAddress", {}).get("address", "") for a in request.attendees],
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        return {
            "id": event.id,
            "subject": event.title,
            "start": {"dateTime": event.start_time.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": event.end_time.isoformat(), "timeZone": "UTC"},
            "isOnlineMeeting": event.is_online_meeting,
            "createdDateTime": event.created_at.isoformat() if event.created_at else None,
        }
    finally:
        db.close()
