"""Pydantic request/response schemas for Teams-HRMS integration.

Defines Bot Framework Activity schemas for message forwarding between
the Teams Replica Bot Service and the HRMS backend webhook endpoint.
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BotFrameworkFrom(BaseModel):
    """Sender identity in a Bot Framework Activity.

    Maps the Teams user identity including email for HRMS user resolution.
    """

    id: str
    name: Optional[str] = None
    aadObjectId: Optional[str] = None
    email: Optional[str] = None  # Email for HRMS user resolution


class BotFrameworkConversation(BaseModel):
    """Conversation reference in a Bot Framework Activity."""

    id: str
    conversationType: Optional[str] = None


class BotFrameworkActivity(BaseModel):
    """Incoming Bot Framework Activity from the Teams Replica Bot Service.

    Uses field alias 'from' -> 'from_field' because 'from' is a Python
    reserved word. The model accepts population by both field name and alias.
    """

    model_config = ConfigDict(populate_by_name=True)

    type: str = "message"
    text: Optional[str] = None
    from_field: Optional[BotFrameworkFrom] = Field(None, alias="from")
    conversation: Optional[BotFrameworkConversation] = None
    serviceUrl: Optional[str] = None
    value: Optional[dict] = None  # For Adaptive Card actions


class BotFrameworkActivityResponse(BaseModel):
    """Response returned from the HRMS webhook to the Bot Service.

    Supports plain text, Adaptive Card attachments, suggestions,
    and follow-up prompts.
    """

    type: str = "message"
    text: Optional[str] = None
    attachments: Optional[list[dict]] = None
    suggestions: Optional[list[str]] = None
    follow_up: Optional[str] = None


class ProactiveMessage(BaseModel):
    """Proactive notification payload sent from HRMS to Bot Service.

    Used for reminders, alerts, and follow-up notifications delivered
    to the user's bot conversation without a preceding user message.
    """

    user_id: str
    conversation_id: str = "bot-001"
    notification_type: str  # reminder, alert, follow_up
    text: str
    attachments: Optional[list[dict]] = None
