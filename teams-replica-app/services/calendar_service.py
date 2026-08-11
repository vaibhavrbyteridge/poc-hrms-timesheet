"""Calendar service - Business logic for calendar operations."""
import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import CalendarEvent, Notification


class CalendarService:
    """Handles calendar-related business logic."""

    def __init__(self, db: Session):
        self.db = db

    def create_event(
        self,
        user_id: str,
        title: str,
        start_time: datetime,
        end_time: datetime,
        description: Optional[str] = None,
        location: Optional[str] = None,
        is_all_day: bool = False,
        is_online_meeting: bool = False,
        attendees: Optional[List[str]] = None,
        reminder_minutes: int = 15,
    ) -> CalendarEvent:
        """Create a new calendar event."""
        event = CalendarEvent(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title,
            description=description,
            location=location,
            start_time=start_time,
            end_time=end_time,
            is_all_day=is_all_day,
            is_online_meeting=is_online_meeting,
            attendees=attendees or [],
            reminder_minutes=reminder_minutes,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        # Notify attendees
        if attendees:
            for attendee_id in attendees:
                if attendee_id != user_id:
                    notification = Notification(
                        id=str(uuid.uuid4()),
                        user_id=attendee_id,
                        title=f"New event: {title}",
                        body=f"You've been invited to '{title}' on {start_time.strftime('%b %d at %H:%M')}",
                        notification_type="meeting",
                        reference_id=event.id,
                    )
                    self.db.add(notification)
            self.db.commit()

        return event

    def get_events(
        self,
        user_id: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> List[CalendarEvent]:
        """Get calendar events for a user within a date range."""
        query = (
            self.db.query(CalendarEvent)
            .filter(CalendarEvent.user_id == user_id)
            .filter(CalendarEvent.status != "cancelled")
            .order_by(CalendarEvent.start_time.asc())
        )

        if start:
            query = query.filter(CalendarEvent.end_time >= start)
        if end:
            query = query.filter(CalendarEvent.start_time <= end)

        return query.all()

    def get_event(self, event_id: str) -> Optional[CalendarEvent]:
        """Get a single event by ID."""
        return self.db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()

    def update_event(
        self,
        event_id: str,
        user_id: str,
        **kwargs,
    ) -> Optional[CalendarEvent]:
        """Update a calendar event."""
        event = self.db.query(CalendarEvent).filter(
            CalendarEvent.id == event_id,
            CalendarEvent.user_id == user_id,
        ).first()

        if not event:
            return None

        for key, value in kwargs.items():
            if hasattr(event, key) and value is not None:
                setattr(event, key, value)

        self.db.commit()
        self.db.refresh(event)
        return event

    def cancel_event(self, event_id: str, user_id: str) -> bool:
        """Cancel a calendar event."""
        event = self.db.query(CalendarEvent).filter(
            CalendarEvent.id == event_id,
            CalendarEvent.user_id == user_id,
        ).first()

        if not event:
            return False

        event.status = "cancelled"
        self.db.commit()
        return True

    def get_upcoming_events(self, user_id: str, limit: int = 5) -> List[CalendarEvent]:
        """Get upcoming events for a user."""
        now = datetime.utcnow()
        return (
            self.db.query(CalendarEvent)
            .filter(
                CalendarEvent.user_id == user_id,
                CalendarEvent.start_time >= now,
                CalendarEvent.status != "cancelled",
            )
            .order_by(CalendarEvent.start_time.asc())
            .limit(limit)
            .all()
        )
