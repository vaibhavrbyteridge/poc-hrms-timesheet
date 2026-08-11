"""
BotAdapter - Handles communication with the Bot Framework service.
Forwards messages to external bot applications and processes responses.
"""
import os
from typing import Optional
import httpx
from pydantic import BaseModel


class BotActivity(BaseModel):
    """Activity payload for bot communication."""
    type: str = "message"
    id: Optional[str] = None
    channel_id: str = "msteams"
    from_account: Optional[dict] = None
    conversation: Optional[dict] = None
    recipient: Optional[dict] = None
    text: Optional[str] = None
    value: Optional[dict] = None
    attachments: Optional[list] = None
    entities: Optional[list] = None
    channel_data: Optional[dict] = None


class BotAdapter:
    """
    Adapter for Bot Framework communication.
    Manages message forwarding between the simulator and external bot apps.
    """

    def __init__(self, bot_endpoint: Optional[str] = None):
        self.bot_endpoint = bot_endpoint or os.getenv("EXTERNAL_BOT_URL", "http://localhost:8080/api/teams/messages")
        self._client = httpx.AsyncClient(timeout=30.0)

    async def forward_to_bot(
        self,
        text: str,
        conversation_id: str,
        from_id: str,
        from_name: str,
        email: str,
        value: Optional[dict] = None,
    ) -> dict:
        """Forward a user message to the external bot application.
        
        Uses standard Bot Framework Activity field names (e.g., 'from' not 'from_account')
        to ensure compatibility with real Bot Framework endpoints like the HRMS portal.
        """
        # Use standard Bot Framework field names for external compatibility
        activity_payload = {
            "type": "message",
            "channelId": "msteams",
            "from": {"id": from_id, "name": from_name, "aadObjectId": from_id, "email": email},
            "conversation": {"id": conversation_id, "conversationType": "personal"},
            "recipient": {"id": "bot-001", "name": "Teams Bot"},
            "text": text,
            "serviceUrl": "http://localhost:8003",
        }
        if value:
            activity_payload["value"] = value
            if not text:
                activity_payload["text"] = None

        try:
            response = await self._client.post(
                self.bot_endpoint,
                json=activity_payload,
                headers={"Authorization": "Bearer mock-bot-token"},
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 201:
                return {"status": "accepted", "message": "Activity processed"}
            else:
                return {"status": "error", "code": response.status_code}
        except httpx.ConnectError:
            return {"status": "unavailable", "message": "Bot endpoint not reachable"}
        except httpx.HTTPError as e:
            return {"error": str(e), "status": "failed"}

    async def forward_card_action(
        self,
        action: str,
        entry_id: str,
        conversation_id: str,
        from_id: str,
        email: str,
    ) -> dict:
        """Forward an Adaptive Card action (approve/reject) to the bot.
        
        Constructs a Bot Framework Activity with value field containing
        the action type and entry_id, then sends to EXTERNAL_BOT_URL.
        """
        activity_payload = {
            "type": "message",
            "channelId": "msteams",
            "from": {"id": from_id, "aadObjectId": from_id, "email": email},
            "conversation": {"id": conversation_id, "conversationType": "personal"},
            "recipient": {"id": "bot-001", "name": "Teams Bot"},
            "text": None,
            "value": {"action": action, "entry_id": entry_id},
            "serviceUrl": "http://localhost:8003",
        }

        try:
            response = await self._client.post(
                self.bot_endpoint,
                json=activity_payload,
                headers={"Authorization": "Bearer mock-bot-token"},
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 201:
                return {"status": "accepted", "message": "Activity processed"}
            else:
                return {"status": "error", "code": response.status_code}
        except httpx.ConnectError:
            return {"status": "unavailable", "message": "Bot endpoint not reachable"}
        except httpx.HTTPError as e:
            return {"error": str(e), "status": "failed"}

    async def forward_invoke(
        self,
        name: str,
        value: dict,
        conversation_id: str,
        from_id: str,
        from_name: str,
        email: str = "",
    ) -> dict:
        """Forward an invoke activity (adaptive card action) to the bot.
        
        Uses standard Bot Framework Activity format with 'from' field
        for compatibility with real Bot Framework endpoints.
        """
        # Standard Bot Framework Activity format for invoke/action
        activity_payload = {
            "type": "message",
            "channelId": "msteams",
            "from": {"id": from_id, "name": from_name, "aadObjectId": from_id, "email": email},
            "conversation": {"id": conversation_id, "conversationType": "personal"},
            "recipient": {"id": "bot-001", "name": "Teams Bot"},
            "text": None,
            "value": value,
            "serviceUrl": "http://localhost:8003",
        }

        try:
            response = await self._client.post(
                self.bot_endpoint,
                json=activity_payload,
                headers={"Authorization": "Bearer mock-bot-token"},
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 201:
                return {"status": "accepted", "message": "Activity processed"}
            else:
                return {"status": "error", "code": response.status_code}
        except httpx.ConnectError:
            return {"status": "unavailable", "message": "Bot endpoint not reachable"}
        except httpx.HTTPError as e:
            return {"error": str(e), "status": "failed"}

    async def send_proactive_message(
        self,
        conversation_id: str,
        text: str,
        attachments: Optional[list] = None,
    ) -> dict:
        """Send a proactive message from bot to user."""
        activity = BotActivity(
            type="message",
            channel_id="msteams",
            from_account={"id": "bot-001", "name": "Teams Bot", "role": "bot"},
            conversation={"id": conversation_id},
            text=text,
            attachments=attachments,
        )

        return {
            "type": "message",
            "text": text,
            "from": activity.from_account,
            "conversation": activity.conversation,
            "attachments": attachments,
        }

    async def process_bot_response(self, response_data: dict) -> dict:
        """Process a response from the external bot and normalize it."""
        activities = response_data.get("activities", [response_data])
        processed = []

        for activity in activities:
            processed_activity = {
                "type": activity.get("type", "message"),
                "text": activity.get("text", ""),
                "attachments": activity.get("attachments", []),
            }

            # Check for adaptive cards
            for att in processed_activity["attachments"]:
                if att.get("contentType") == "application/vnd.microsoft.card.adaptive":
                    processed_activity["has_adaptive_card"] = True
                    break

            processed.append(processed_activity)

        return {"activities": processed, "count": len(processed)}

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()
