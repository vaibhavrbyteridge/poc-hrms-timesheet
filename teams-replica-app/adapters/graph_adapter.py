"""
GraphAdapter - Handles communication with Microsoft Graph API (or mock).
Provides user profile, calendar, chat, and messaging operations.
"""
import os
from typing import Optional
import httpx


class GraphAdapter:
    """
    Adapter for Microsoft Graph API.
    All Graph API calls go through this adapter, making it easy to
    swap between the mock service and real Microsoft Graph.
    """

    def __init__(self, base_url: Optional[str] = None, access_token: Optional[str] = None):
        self.base_url = base_url or os.getenv("GRAPH_API_URL", "http://localhost:8001")
        self.access_token = access_token
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=30.0,
        )

    def _headers(self) -> dict:
        """Build authorization headers."""
        headers = {"Content-Type": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    def set_token(self, token: str):
        """Update the access token."""
        self.access_token = token

    async def get_me(self) -> dict:
        """GET /me - Get current user profile."""
        response = await self._client.get("/me", headers=self._headers())
        response.raise_for_status()
        return response.json()

    async def get_my_events(self, top: int = 10) -> dict:
        """GET /me/events - Get user's calendar events."""
        response = await self._client.get(
            "/me/events",
            headers=self._headers(),
            params={"$top": top},
        )
        response.raise_for_status()
        return response.json()

    async def get_my_chats(self) -> dict:
        """GET /me/chats - Get user's chat conversations."""
        response = await self._client.get("/me/chats", headers=self._headers())
        response.raise_for_status()
        return response.json()

    async def get_my_messages(self, chat_id: Optional[str] = None) -> dict:
        """GET /me/messages - Get messages, optionally filtered by chat."""
        params = {}
        if chat_id:
            params["chatId"] = chat_id
        response = await self._client.get(
            "/me/messages",
            headers=self._headers(),
            params=params,
        )
        response.raise_for_status()
        return response.json()

    async def get_my_calendar(self, start: Optional[str] = None, end: Optional[str] = None) -> dict:
        """GET /me/calendar - Get calendar view."""
        params = {}
        if start:
            params["startDateTime"] = start
        if end:
            params["endDateTime"] = end
        response = await self._client.get(
            "/me/calendar",
            headers=self._headers(),
            params=params,
        )
        response.raise_for_status()
        return response.json()

    async def send_message(self, chat_id: str, content: str) -> dict:
        """POST /me/sendMessage - Send a message to a chat."""
        payload = {
            "chatId": chat_id,
            "body": {
                "contentType": "text",
                "content": content,
            },
        }
        response = await self._client.post(
            "/me/sendMessage",
            headers=self._headers(),
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    async def create_event(
        self,
        subject: str,
        start: str,
        end: str,
        attendees: Optional[list] = None,
        is_online: bool = False,
    ) -> dict:
        """Create a calendar event."""
        payload = {
            "subject": subject,
            "start": {"dateTime": start, "timeZone": "UTC"},
            "end": {"dateTime": end, "timeZone": "UTC"},
            "attendees": attendees or [],
            "isOnlineMeeting": is_online,
        }
        response = await self._client.post(
            "/me/events",
            headers=self._headers(),
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    async def get_user(self, user_id: str) -> dict:
        """Get a specific user by ID."""
        response = await self._client.get(
            f"/users/{user_id}",
            headers=self._headers(),
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()
