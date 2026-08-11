"""User profile request/response schemas."""

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    """Schema for user profile data."""

    id: UUID
    name: str = Field(max_length=100)
    email: str = Field(max_length=254)
    employee_id: str
    role: Literal["user", "admin"]
    manager_name: Optional[str] = Field(None, max_length=100)
    manager_email: Optional[str] = Field(None, max_length=254)

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    """Schema for paginated user list (admin endpoint)."""

    items: list[UserProfile]
    total: int = Field(ge=0)
