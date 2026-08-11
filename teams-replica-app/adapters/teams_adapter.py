"""
TeamsAdapter - Handles all Teams-specific communication patterns.
Translates between internal application format and Teams Bot Framework protocol.
"""
import os
from typing import Optional
import httpx
from pydantic import BaseModel


class Activity(BaseModel):
    """Bot Framework Activity schema."""
    type: str = "message"
    id: Optional[str] = None
    timestamp: Optional[str] = None
    channel_id: str = "msteams"
    from_account: Optional[dict] = None
    conversation: Optional[dict] = None
    recipient: Optional[dict] = None
    text: Optional[str] = None
    attachments: Optional[list] = None
    value: Optional[dict] = None
    service_url: Optional[str] = None


class TeamsAdapter:
    """
    Adapter for Microsoft Teams communication.
    Encapsulates all Teams-specific logic so application code 
    remains independent of Teams protocols.
    """

    def __init__(self, service_url: Optional[str] = None):
        self.service_url = service_url or os.getenv("BOT_SERVICE_URL", "http://localhost:8003")
        self._client = httpx.AsyncClient(timeout=30.0)

    async def send_message(
        self,
        conversation_id: str,
        text: str,
        from_id: str = "bot-001",
        from_name: str = "Teams Bot",
        attachments: Optional[list] = None,
    ) -> dict:
        """Send a message to a Teams conversation."""
        activity = Activity(
            type="message",
            channel_id="msteams",
            from_account={"id": from_id, "name": from_name},
            conversation={"id": conversation_id},
            text=text,
            attachments=attachments,
            service_url=self.service_url,
        )
        return await self._post_activity(activity)

    async def send_adaptive_card(
        self,
        conversation_id: str,
        card: dict,
        from_id: str = "bot-001",
        from_name: str = "Teams Bot",
    ) -> dict:
        """Send an Adaptive Card to a Teams conversation."""
        attachment = {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": card,
        }
        return await self.send_message(
            conversation_id=conversation_id,
            text="",
            from_id=from_id,
            from_name=from_name,
            attachments=[attachment],
        )

    async def send_typing_indicator(self, conversation_id: str) -> dict:
        """Send typing indicator to conversation."""
        activity = Activity(
            type="typing",
            channel_id="msteams",
            conversation={"id": conversation_id},
        )
        return await self._post_activity(activity)

    async def handle_incoming_activity(self, activity_data: dict) -> dict:
        """Process an incoming activity from Teams."""
        activity_type = activity_data.get("type", "message")

        if activity_type == "message":
            return await self._handle_message(activity_data)
        elif activity_type == "invoke":
            return await self._handle_invoke(activity_data)
        elif activity_type == "conversationUpdate":
            return await self._handle_conversation_update(activity_data)
        else:
            return {"status": "ignored", "type": activity_type}

    async def _handle_message(self, activity_data: dict) -> dict:
        """Handle incoming message activity."""
        return {
            "type": "message",
            "text": activity_data.get("text", ""),
            "from": activity_data.get("from", {}),
            "conversation": activity_data.get("conversation", {}),
            "timestamp": activity_data.get("timestamp"),
        }

    async def _handle_invoke(self, activity_data: dict) -> dict:
        """Handle invoke activity (e.g., Adaptive Card actions)."""
        return {
            "type": "invoke",
            "name": activity_data.get("name", ""),
            "value": activity_data.get("value", {}),
            "conversation": activity_data.get("conversation", {}),
        }

    async def _handle_conversation_update(self, activity_data: dict) -> dict:
        """Handle conversation update (member added/removed)."""
        return {
            "type": "conversationUpdate",
            "members_added": activity_data.get("membersAdded", []),
            "members_removed": activity_data.get("membersRemoved", []),
        }

    async def _post_activity(self, activity: Activity) -> dict:
        """Post activity to the bot service."""
        try:
            response = await self._client.post(
                f"{self.service_url}/api/messages",
                json=activity.model_dump(exclude_none=True),
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            return {"error": str(e), "status": "failed"}

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()
