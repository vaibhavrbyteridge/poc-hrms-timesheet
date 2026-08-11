"""Chat service - Business logic for messaging operations."""
import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from database.models import Message, Channel, User, Notification


class ChatService:
    """Handles all chat/messaging business logic independent of Microsoft services."""

    def __init__(self, db: Session):
        self.db = db

    def send_message(
        self,
        channel_id: str,
        sender_id: str,
        content: str,
        message_type: str = "text",
        reply_to_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Message:
        """Send a message to a channel."""
        message = Message(
            id=str(uuid.uuid4()),
            channel_id=channel_id,
            sender_id=sender_id,
            content=content,
            message_type=message_type,
            reply_to_id=reply_to_id,
            message_metadata=metadata,
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)

        # Create notifications for channel members
        self._notify_channel_members(channel_id, sender_id, content)

        return message

    def get_messages(
        self,
        channel_id: str,
        limit: int = 50,
        before: Optional[str] = None,
    ) -> List[Message]:
        """Get messages for a channel, ordered by creation time."""
        query = (
            self.db.query(Message)
            .filter(Message.channel_id == channel_id)
            .filter(Message.is_deleted == False)
            .order_by(Message.created_at.desc())
        )

        if before:
            query = query.filter(Message.created_at < before)

        return query.limit(limit).all()

    def get_conversations(self, user_id: str) -> List[dict]:
        """Get all conversations (channels) for a user."""
        channels = self.db.query(Channel).all()
        result = []
        for channel in channels:
            members = channel.members or []
            if user_id in members:
                last_message = (
                    self.db.query(Message)
                    .filter(Message.channel_id == channel.id)
                    .order_by(Message.created_at.desc())
                    .first()
                )
                result.append({
                    "id": channel.id,
                    "name": channel.name,
                    "type": channel.channel_type,
                    "description": channel.description,
                    "last_message": {
                        "text": last_message.content if last_message else None,
                        "sender_id": last_message.sender_id if last_message else None,
                        "timestamp": last_message.created_at.isoformat() if last_message else None,
                    },
                    "members": members,
                })
        return result

    def edit_message(self, message_id: str, sender_id: str, new_content: str) -> Optional[Message]:
        """Edit an existing message."""
        message = self.db.query(Message).filter(
            Message.id == message_id,
            Message.sender_id == sender_id,
        ).first()

        if not message:
            return None

        message.content = new_content
        message.is_edited = True
        message.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(message)
        return message

    def delete_message(self, message_id: str, sender_id: str) -> bool:
        """Soft-delete a message."""
        message = self.db.query(Message).filter(
            Message.id == message_id,
            Message.sender_id == sender_id,
        ).first()

        if not message:
            return False

        message.is_deleted = True
        self.db.commit()
        return True

    def create_channel(
        self,
        name: str,
        created_by: str,
        channel_type: str = "standard",
        description: Optional[str] = None,
        members: Optional[List[str]] = None,
    ) -> Channel:
        """Create a new channel."""
        channel = Channel(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            channel_type=channel_type,
            created_by=created_by,
            members=members or [created_by],
        )
        self.db.add(channel)
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def _notify_channel_members(self, channel_id: str, sender_id: str, content: str):
        """Create notifications for channel members when a message is sent."""
        channel = self.db.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            return

        sender = self.db.query(User).filter(User.id == sender_id).first()
        sender_name = sender.display_name if sender else "Unknown"

        members = channel.members or []
        for member_id in members:
            if member_id == sender_id:
                continue
            notification = Notification(
                id=str(uuid.uuid4()),
                user_id=member_id,
                title=f"New message in {channel.name}",
                body=f"{sender_name}: {content[:100]}",
                notification_type="message",
                source=channel.name,
                reference_id=channel_id,
            )
            self.db.add(notification)

        self.db.commit()
