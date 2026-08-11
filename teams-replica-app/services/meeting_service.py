"""Meeting service - Business logic for meeting operations."""
import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import Meeting, CalendarEvent, Notification


class MeetingService:
    """Handles meeting-related business logic."""

    def __init__(self, db: Session):
        self.db = db

    def create_meeting(
        self,
        title: str,
        organizer_id: str,
        start_time: datetime,
        end_time: datetime,
        description: Optional[str] = None,
        attendees: Optional[List[str]] = None,
        is_recurring: bool = False,
        recurrence_pattern: Optional[dict] = None,
    ) -> Meeting:
        """Create a new meeting and associated calendar events."""
        meeting_id = str(uuid.uuid4())
        meeting_url = f"http://localhost:3000/meeting/{meeting_id}"

        meeting = Meeting(
            id=meeting_id,
            title=title,
            description=description,
            organizer_id=organizer_id,
            start_time=start_time,
            end_time=end_time,
            meeting_url=meeting_url,
            is_recurring=is_recurring,
            recurrence_pattern=recurrence_pattern,
            attendees=attendees or [],
        )
        self.db.add(meeting)

        # Create calendar events for organizer and attendees
        all_participants = [organizer_id] + (attendees or [])
        for participant_id in all_participants:
            event = CalendarEvent(
                id=str(uuid.uuid4()),
                user_id=participant_id,
                title=title,
                description=description,
                start_time=start_time,
                end_time=end_time,
                is_online_meeting=True,
                meeting_id=meeting_id,
                attendees=all_participants,
            )
            self.db.add(event)

        # Notify attendees
        if attendees:
            for attendee_id in attendees:
                notification = Notification(
                    id=str(uuid.uuid4()),
                    user_id=attendee_id,
                    title=f"Meeting invitation: {title}",
                    body=f"You've been invited to '{title}' starting {start_time.strftime('%b %d at %H:%M')}",
                    notification_type="meeting",
                    reference_id=meeting_id,
                )
                self.db.add(notification)

        self.db.commit()
        self.db.refresh(meeting)
        return meeting

    def get_meeting(self, meeting_id: str) -> Optional[Meeting]:
        """Get a meeting by ID."""
        return self.db.query(Meeting).filter(Meeting.id == meeting_id).first()

    def get_user_meetings(
        self,
        user_id: str,
        upcoming_only: bool = True,
    ) -> List[Meeting]:
        """Get meetings for a user."""
        query = self.db.query(Meeting).filter(
            Meeting.status != "cancelled"
        )

        if upcoming_only:
            query = query.filter(Meeting.start_time >= datetime.utcnow())

        # Filter by organizer or attendee
        meetings = query.order_by(Meeting.start_time.asc()).all()
        return [
            m for m in meetings
            if m.organizer_id == user_id or user_id in (m.attendees or [])
        ]

    def cancel_meeting(self, meeting_id: str, organizer_id: str) -> bool:
        """Cancel a meeting."""
        meeting = self.db.query(Meeting).filter(
            Meeting.id == meeting_id,
            Meeting.organizer_id == organizer_id,
        ).first()

        if not meeting:
            return False

        meeting.status = "cancelled"

        # Notify attendees
        for attendee_id in (meeting.attendees or []):
            notification = Notification(
                id=str(uuid.uuid4()),
                user_id=attendee_id,
                title=f"Meeting cancelled: {meeting.title}",
                body=f"The meeting '{meeting.title}' has been cancelled.",
                notification_type="meeting",
                reference_id=meeting_id,
            )
            self.db.add(notification)

        self.db.commit()
        return True

    def start_meeting(self, meeting_id: str) -> Optional[Meeting]:
        """Mark a meeting as in progress."""
        meeting = self.db.query(Meeting).filter(Meeting.id == meeting_id).first()
        if meeting:
            meeting.status = "in_progress"
            self.db.commit()
            self.db.refresh(meeting)
        return meeting

    def end_meeting(self, meeting_id: str) -> Optional[Meeting]:
        """Mark a meeting as ended."""
        meeting = self.db.query(Meeting).filter(Meeting.id == meeting_id).first()
        if meeting:
            meeting.status = "ended"
            self.db.commit()
            self.db.refresh(meeting)
        return meeting
