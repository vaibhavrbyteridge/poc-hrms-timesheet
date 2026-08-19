"""
Mock Microsoft Graph API Service.
Simulates Graph API endpoints for user profiles, calendar, chats, and messaging.
Includes admin endpoints for managing calendar events for testing.
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, date
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from jose import jwt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import get_db, init_db, SessionLocal
from database.models import User, Channel, Message, CalendarEvent, Meeting


# --- Admin Schemas ---

class AdminEventCreate(BaseModel):
    """Schema for creating a calendar event via admin API."""
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime
    location: Optional[str] = None
    is_online_meeting: bool = True
    attendees: List[str] = []
    user_id: str = "user-001"


class AdminEventUpdate(BaseModel):
    """Schema for updating a calendar event via admin API."""
    title: Optional[str] = None
    description: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: Optional[str] = None
    is_online_meeting: Optional[bool] = None
    attendees: Optional[List[str]] = None


class CloneTemplateRequest(BaseModel):
    """Schema for cloning template events to a target date."""
    target_date: str  # ISO format date string (YYYY-MM-DD)


# Predefined template events (hardcoded for simplicity)
TEMPLATE_EVENTS = [
    {"title": "Daily Standup", "description": "Daily sync with the engineering team", "start_hour": 9, "start_min": 30, "duration_min": 15, "is_online": True},
    {"title": "Code Review - SCRUM-112", "description": "Review PR for task 2 on hrms", "start_hour": 11, "start_min": 0, "duration_min": 45, "is_online": True},
    {"title": "Sprint Planning - Sprint 15", "description": "Plan Sprint 15 stories", "start_hour": 14, "start_min": 0, "duration_min": 90, "is_online": True},
    {"title": "1:1 with Team Lead", "description": "Weekly catchup with team lead", "start_hour": 16, "start_min": 0, "duration_min": 30, "is_online": True},
]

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


# =============================================================================
# ADMIN ENDPOINTS - For managing calendar events via UI
# =============================================================================


@app.get("/admin/events")
async def admin_list_events(
    date_filter: Optional[str] = Query(default=None, alias="date"),
    user_id: str = Query(default="user-001"),
):
    """GET /admin/events - List all calendar events with optional date filter.
    
    Args:
        date_filter: Optional ISO date string (YYYY-MM-DD) to filter events.
        user_id: User ID to filter events (default: user-001).
    """
    db = SessionLocal()
    try:
        query = db.query(CalendarEvent).filter(CalendarEvent.user_id == user_id)
        
        if date_filter:
            try:
                target_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
                day_start = datetime.combine(target_date, datetime.min.time())
                day_end = datetime.combine(target_date + timedelta(days=1), datetime.min.time())
                query = query.filter(
                    CalendarEvent.start_time >= day_start,
                    CalendarEvent.start_time < day_end
                )
            except ValueError:
                pass
        
        events = query.order_by(CalendarEvent.start_time.asc()).all()
        
        return {
            "events": [
                {
                    "id": e.id,
                    "title": e.title,
                    "description": e.description or "",
                    "location": e.location or "",
                    "start_time": e.start_time.isoformat(),
                    "end_time": e.end_time.isoformat(),
                    "is_online_meeting": e.is_online_meeting,
                    "is_all_day": e.is_all_day,
                    "attendees": e.attendees or [],
                    "status": e.status,
                    "user_id": e.user_id,
                }
                for e in events
            ],
            "count": len(events),
            "date_filter": date_filter,
        }
    finally:
        db.close()


@app.get("/admin/events/{event_id}")
async def admin_get_event(event_id: str):
    """GET /admin/events/{id} - Get a single event by ID."""
    db = SessionLocal()
    try:
        event = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        
        return {
            "id": event.id,
            "title": event.title,
            "description": event.description or "",
            "location": event.location or "",
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "is_online_meeting": event.is_online_meeting,
            "is_all_day": event.is_all_day,
            "attendees": event.attendees or [],
            "status": event.status,
            "user_id": event.user_id,
        }
    finally:
        db.close()


@app.post("/admin/events")
async def admin_create_event(request: AdminEventCreate):
    """POST /admin/events - Create a new calendar event."""
    db = SessionLocal()
    try:
        event = CalendarEvent(
            id=str(uuid.uuid4()),
            user_id=request.user_id,
            title=request.title,
            description=request.description,
            location=request.location,
            start_time=request.start_time,
            end_time=request.end_time,
            is_online_meeting=request.is_online_meeting,
            attendees=request.attendees,
            status="confirmed",
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        
        return {
            "id": event.id,
            "title": event.title,
            "description": event.description or "",
            "location": event.location or "",
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "is_online_meeting": event.is_online_meeting,
            "attendees": event.attendees or [],
            "status": event.status,
            "user_id": event.user_id,
            "message": "Event created successfully",
        }
    finally:
        db.close()


@app.put("/admin/events/{event_id}")
async def admin_update_event(event_id: str, request: AdminEventUpdate):
    """PUT /admin/events/{id} - Update an existing calendar event."""
    db = SessionLocal()
    try:
        event = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        
        # Update only provided fields
        if request.title is not None:
            event.title = request.title
        if request.description is not None:
            event.description = request.description
        if request.location is not None:
            event.location = request.location
        if request.start_time is not None:
            event.start_time = request.start_time
        if request.end_time is not None:
            event.end_time = request.end_time
        if request.is_online_meeting is not None:
            event.is_online_meeting = request.is_online_meeting
        if request.attendees is not None:
            event.attendees = request.attendees
        
        db.commit()
        db.refresh(event)
        
        return {
            "id": event.id,
            "title": event.title,
            "description": event.description or "",
            "location": event.location or "",
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "is_online_meeting": event.is_online_meeting,
            "attendees": event.attendees or [],
            "status": event.status,
            "user_id": event.user_id,
            "message": "Event updated successfully",
        }
    finally:
        db.close()


@app.delete("/admin/events/{event_id}")
async def admin_delete_event(event_id: str):
    """DELETE /admin/events/{id} - Delete a calendar event."""
    db = SessionLocal()
    try:
        event = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        
        event_title = event.title
        db.delete(event)
        db.commit()
        
        return {
            "message": f"Event '{event_title}' deleted successfully",
            "deleted_id": event_id,
        }
    finally:
        db.close()


@app.get("/admin/templates")
async def admin_get_templates():
    """GET /admin/templates - Get predefined event templates."""
    return {
        "templates": TEMPLATE_EVENTS,
        "count": len(TEMPLATE_EVENTS),
    }


@app.post("/admin/events/clone-templates")
async def admin_clone_templates(request: CloneTemplateRequest):
    """POST /admin/events/clone-templates - Clone template events to a target date.
    
    Creates all predefined template events for the specified date.
    Useful for quickly setting up test data for a new day.
    """
    db = SessionLocal()
    try:
        target_date = datetime.strptime(request.target_date, "%Y-%m-%d").date()
        user_id = "user-001"
        
        # Delete existing events for that date first (optional - clean slate)
        day_start = datetime.combine(target_date, datetime.min.time())
        day_end = datetime.combine(target_date + timedelta(days=1), datetime.min.time())
        
        existing = db.query(CalendarEvent).filter(
            CalendarEvent.user_id == user_id,
            CalendarEvent.start_time >= day_start,
            CalendarEvent.start_time < day_end
        ).all()
        
        for e in existing:
            db.delete(e)
        
        # Create new events from templates
        created_events = []
        for template in TEMPLATE_EVENTS:
            start_time = datetime.combine(
                target_date,
                datetime.min.time().replace(hour=template["start_hour"], minute=template["start_min"])
            )
            end_time = start_time + timedelta(minutes=template["duration_min"])
            
            event = CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=user_id,
                title=template["title"],
                description=template["description"],
                start_time=start_time,
                end_time=end_time,
                is_online_meeting=template["is_online"],
                attendees=["user-001", "user-002"],
                status="confirmed",
            )
            db.add(event)
            created_events.append({
                "title": event.title,
                "start_time": event.start_time.isoformat(),
                "end_time": event.end_time.isoformat(),
            })
        
        db.commit()
        
        return {
            "message": f"Created {len(created_events)} events for {request.target_date}",
            "target_date": request.target_date,
            "events_created": created_events,
            "events_deleted": len(existing),
        }
    finally:
        db.close()
