"""Database connection and session management."""
import os
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/teams.db")

# For SQLite, we need check_same_thread=False for FastAPI async
connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Create all tables and seed initial data."""
    Base.metadata.create_all(bind=engine)
    _seed_data()


def _seed_data():
    """Seed the database with initial demo data."""
    import hashlib
    from database.models import User, Channel
    import uuid
    from datetime import datetime

    def _hash(pw: str) -> str:
        return hashlib.sha256(pw.encode()).hexdigest()

    db = SessionLocal()
    try:
        # Check if data already exists
        if db.query(User).first():
            return

        # Create demo users
        users = [
            User(
                id="user-001",
                email="vaibhavr@byteridge.com",
                display_name="Vaibhav Satish Rokde",
                password_hash=_hash("password123"),
                status="available",
                role="admin",
                job_title="Software Engineer",
                department="Engineering",
            ),
            User(
                id="user-002",
                email="bob@contoso.com",
                display_name="Bob Smith",
                password_hash=_hash("password123"),
                status="available",
                role="user",
                job_title="Senior Developer",
                department="Engineering",
            ),
            User(
                id="user-003",
                email="carol@contoso.com",
                display_name="Carol Williams",
                password_hash=_hash("password123"),
                status="busy",
                role="user",
                job_title="Product Manager",
                department="Product",
            ),
            User(
                id="bot-001",
                email="bot@contoso.com",
                display_name="Teams Bot",
                password_hash=_hash("bot-secret"),
                status="available",
                role="bot",
                job_title="AI Assistant",
                department="IT",
            ),
        ]

        for user in users:
            db.add(user)

        # Create demo channels
        channels = [
            Channel(
                id="channel-general",
                name="General",
                description="General discussion channel",
                channel_type="standard",
                team_id="team-001",
                created_by="user-001",
                members=["user-001", "user-002", "user-003", "bot-001"],
            ),
            Channel(
                id="channel-engineering",
                name="Engineering",
                description="Engineering team discussions",
                channel_type="standard",
                team_id="team-001",
                created_by="user-001",
                members=["user-001", "user-002"],
            ),
            Channel(
                id="channel-dm-alice-bob",
                name="Vaibhav & Bob",
                description=None,
                channel_type="direct_message",
                created_by="user-001",
                members=["user-001", "user-002"],
            ),
            # Timesheet Management Chat Bot conversation
            # Dedicated bot conversation where all messages are auto-forwarded to HRMS
            Channel(
                id="bot-timesheet",
                name="Timesheet Management Bot",
                description="AI-powered timesheet assistant. Ask about your day, log timesheets, get suggestions.",
                channel_type="bot",
                created_by="bot-001",
                members=["user-001", "user-002", "user-003", "bot-001"],
            ),
        ]

        for channel in channels:
            db.add(channel)

        # Create calendar events and meetings for Vaibhav
        from database.models import CalendarEvent, Meeting

        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow = today + timedelta(days=1)
        day_after = today + timedelta(days=2)

        meetings = [
            Meeting(
                id="meeting-001",
                title="Daily Standup",
                description="Daily sync with the engineering team",
                organizer_id="user-001",
                start_time=today.replace(hour=9, minute=30),
                end_time=today.replace(hour=9, minute=45),
                attendees=["user-001", "user-002", "user-003"],
                status="scheduled",
            ),
            Meeting(
                id="meeting-002",
                title="Sprint Planning - Sprint 14",
                description="Plan upcoming sprint stories and assign tasks",
                organizer_id="user-002",
                start_time=today.replace(hour=14, minute=0),
                end_time=today.replace(hour=15, minute=30),
                attendees=["user-001", "user-002", "user-003"],
                status="scheduled",
            ),
            Meeting(
                id="meeting-003",
                title="1:1 with Bob",
                description="Weekly one-on-one catch-up",
                organizer_id="user-001",
                start_time=tomorrow.replace(hour=11, minute=0),
                end_time=tomorrow.replace(hour=11, minute=30),
                attendees=["user-001", "user-002"],
                status="scheduled",
            ),
            Meeting(
                id="meeting-004",
                title="Client Demo - SCRUM Project",
                description="Demo sprint deliverables to the client",
                organizer_id="user-001",
                start_time=day_after.replace(hour=16, minute=0),
                end_time=day_after.replace(hour=17, minute=0),
                attendees=["user-001", "user-002", "user-003"],
                status="scheduled",
            ),
        ]

        for meeting in meetings:
            db.add(meeting)

        calendar_events = [
            # Today's events
            CalendarEvent(
                id="event-001",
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
                id="event-002",
                user_id="user-001",
                title="Code Review - SCRUM-42",
                description="Review PR for login feature",
                start_time=today.replace(hour=11, minute=0),
                end_time=today.replace(hour=11, minute=45),
                is_online_meeting=False,
                attendees=["user-001", "user-002"],
                status="confirmed",
            ),
            CalendarEvent(
                id="event-003",
                user_id="user-001",
                title="Sprint Planning - Sprint 14",
                description="Plan upcoming sprint stories",
                start_time=today.replace(hour=14, minute=0),
                end_time=today.replace(hour=15, minute=30),
                is_online_meeting=True,
                meeting_id="meeting-002",
                attendees=["user-001", "user-002", "user-003"],
                status="confirmed",
            ),
            # Tomorrow's events
            CalendarEvent(
                id="event-004",
                user_id="user-001",
                title="1:1 with Bob",
                description="Weekly sync",
                start_time=tomorrow.replace(hour=11, minute=0),
                end_time=tomorrow.replace(hour=11, minute=30),
                is_online_meeting=True,
                meeting_id="meeting-003",
                attendees=["user-001", "user-002"],
                status="confirmed",
            ),
            CalendarEvent(
                id="event-005",
                user_id="user-001",
                title="Lunch Break",
                description=None,
                start_time=tomorrow.replace(hour=13, minute=0),
                end_time=tomorrow.replace(hour=14, minute=0),
                is_online_meeting=False,
                attendees=[],
                status="confirmed",
            ),
            # Day after tomorrow
            CalendarEvent(
                id="event-006",
                user_id="user-001",
                title="Client Demo - SCRUM Project",
                description="Demo sprint deliverables",
                start_time=day_after.replace(hour=16, minute=0),
                end_time=day_after.replace(hour=17, minute=0),
                is_online_meeting=True,
                meeting_id="meeting-004",
                attendees=["user-001", "user-002", "user-003"],
                status="confirmed",
            ),
        ]

        for event in calendar_events:
            db.add(event)

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Seed data error (may already exist): {e}")
    finally:
        db.close()


def get_db():
    """FastAPI dependency for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
