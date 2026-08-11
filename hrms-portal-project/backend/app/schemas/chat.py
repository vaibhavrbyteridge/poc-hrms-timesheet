"""Chat message request/response schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """Schema for incoming chat messages."""

    message: str = Field(min_length=1, max_length=2000)
    source: Literal["web", "teams"] = "web"


class ChatResponse(BaseModel):
    """Schema for AI agent chat response."""

    reply: str
    suggestions: list[dict] = Field(default_factory=list)
    follow_up: str | None = None
