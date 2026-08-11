"""Add calendar events for today (Aug 11, 2026) to the Teams replica database."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from database.connection import SessionLocal, init_db
from database.models import CalendarEvent, Meeting

# Initialize DB
init_db()

db = SessionLocal()

# Today: Aug 11, 2026
today = datetime(2026, 8, 11)

# Delete any existing events for today to avoid duplicates
existing = db.query(CalendarEvent).filter(
    CalendarEvent.start_time >= today,
    CalendarEvent.start_time < today.replace(hour=23, minute=59)
).all()
for e in existing:
    db.delete(e)
db.commit()

# Add new events for today
new_events = [
    CalendarEvent(
        id="event-today-001",
        user_id="user-001",
        title="Daily Standup",
        description="Daily sync with the engineering team",
        start_time=today.replace(hour=9, minute=30),
        end_time=today.replace(hour=9, minute=45),
        is_online_meeting=True,
        meeting_id="meeting-001",
        attendees=["user-001", "user-002", "user-003"],
        status="confirmed",
    ),
    CalendarEvent(
        id="event-today-002",
        user_id="user-001",
        title="Code Review - SCRUM-112",
        description="Review PR for task 2 on hrms",
        start_time=today.replace(hour=11, minute=0),
        end_time=today.replace(hour=11, minute=45),
        is_online_meeting=True,
        attendees=["user-001", "user-002"],
        status="confirmed",
    ),
    CalendarEvent(
        id="event-today-003",
        user_id="user-001",
        title="Sprint Planning - Sprint 15",
        description="Plan Sprint 15 stories",
        start_time=today.replace(hour=14, minute=0),
        end_time=today.replace(hour=15, minute=30),
        is_online_meeting=True,
        meeting_id="meeting-002",
        attendees=["user-001", "user-002", "user-003"],
        status="confirmed",
    ),
    CalendarEvent(
        id="event-today-004",
        user_id="user-001",
        title="1:1 with Team Lead",
        description="Weekly catchup with team lead",
        start_time=today.replace(hour=16, minute=0),
        end_time=today.replace(hour=16, minute=30),
        is_online_meeting=True,
        attendees=["user-001", "user-003"],
        status="confirmed",
    ),
]

for event in new_events:
    db.add(event)

db.commit()
print(f"✅ Added {len(new_events)} calendar events for Aug 11, 2026:")
for e in new_events:
    duration_min = int((e.end_time - e.start_time).total_seconds() / 60)
    print(f"  • {e.title} ({e.start_time.strftime('%H:%M')}-{e.end_time.strftime('%H:%M')}, {duration_min}min)")

db.close()
