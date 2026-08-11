"""Common response schemas used across the application."""

from typing import Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class FieldError(BaseModel):
    """Describes a single field validation error."""

    field: str = Field(description="Name of the invalid field")
    value_type: str = Field(description="Type of the rejected value")
    message: str = Field(description="Human-readable explanation of the validation rule violated")


class ErrorResponse(BaseModel):
    """Standard error response body."""

    detail: str = Field(description="High-level error message")
    correlation_id: str = Field(description="Request correlation ID for tracing")
    errors: list[FieldError] = Field(
        default_factory=list,
        description="Field-level validation errors (populated on 422 responses)",
    )


class PaginatedResult(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""

    items: list[T] = Field(description="Page of result items")
    total: int = Field(ge=0, description="Total number of items across all pages")
    page: int = Field(ge=1, description="Current page number")
    pages: int = Field(ge=0, description="Total number of pages")
