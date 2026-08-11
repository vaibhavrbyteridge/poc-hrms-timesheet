"""Authentication request/response schemas."""

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Schema for user login credentials."""

    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    """Schema for successful authentication response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Token lifetime in seconds")


class LogoutResponse(BaseModel):
    """Schema for successful logout response."""

    message: str = "Logged out successfully"
