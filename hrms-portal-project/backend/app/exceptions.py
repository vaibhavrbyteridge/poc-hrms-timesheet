"""Application error hierarchy for structured error handling.

Provides a base AppError class and specific subclasses that map to HTTP status codes.
Each error includes a correlation_id for request tracing (Req 16.2, 16.3, 16.5).
"""

from typing import Any


class AppError(Exception):
    """Base application error.

    All application-specific exceptions should inherit from this class.
    Each error maps to an HTTP status code and carries a user-safe message.
    """

    status_code: int = 500
    default_message: str = "An internal error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(AppError):
    """Raised when request data fails validation (→ 422)."""

    status_code: int = 422
    default_message: str = "Validation failed."

    def __init__(
        self,
        message: str | None = None,
        *,
        field_errors: list[dict[str, Any]] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details=details)
        self.field_errors = field_errors or []


class AuthenticationError(AppError):
    """Raised when authentication fails (→ 401)."""

    status_code: int = 401
    default_message: str = "Authentication required."


class AuthorizationError(AppError):
    """Raised when access is denied due to insufficient permissions (→ 403)."""

    status_code: int = 403
    default_message: str = "Access denied. Insufficient permissions."


class NotFoundError(AppError):
    """Raised when a requested resource is not found (→ 404)."""

    status_code: int = 404
    default_message: str = "Resource not found."


class ConflictError(AppError):
    """Raised when an operation conflicts with current state (→ 409)."""

    status_code: int = 409
    default_message: str = "Operation conflicts with current resource state."


class UserNotFoundError(AppError):
    """Raised when a user cannot be resolved by email (→ 404)."""

    status_code: int = 404
    default_message: str = "User not recognized."
