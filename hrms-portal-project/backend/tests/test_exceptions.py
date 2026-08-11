"""Tests for the AppError hierarchy and global exception handlers."""

import pytest

from app.exceptions import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class TestAppErrorHierarchy:
    """Test the AppError class hierarchy and their default values."""

    def test_base_app_error_defaults(self) -> None:
        """AppError should have 500 status and a default message."""
        err = AppError()
        assert err.status_code == 500
        assert err.message == "An internal error occurred."
        assert err.details == {}

    def test_base_app_error_custom_message(self) -> None:
        """AppError should accept a custom message."""
        err = AppError("Custom error", details={"key": "value"})
        assert err.message == "Custom error"
        assert err.details == {"key": "value"}
        assert str(err) == "Custom error"

    def test_validation_error(self) -> None:
        """ValidationError should have 422 status and support field_errors."""
        err = ValidationError(
            "Invalid input",
            field_errors=[{"field": "hours", "message": "Must be positive", "type": "value_error"}],
        )
        assert err.status_code == 422
        assert err.message == "Invalid input"
        assert len(err.field_errors) == 1
        assert err.field_errors[0]["field"] == "hours"

    def test_validation_error_defaults(self) -> None:
        """ValidationError with no args should use defaults."""
        err = ValidationError()
        assert err.status_code == 422
        assert err.message == "Validation failed."
        assert err.field_errors == []

    def test_authentication_error(self) -> None:
        """AuthenticationError should have 401 status."""
        err = AuthenticationError()
        assert err.status_code == 401
        assert err.message == "Authentication required."

    def test_authentication_error_custom_message(self) -> None:
        """AuthenticationError should accept custom message."""
        err = AuthenticationError("Invalid token")
        assert err.message == "Invalid token"
        assert err.status_code == 401

    def test_authorization_error(self) -> None:
        """AuthorizationError should have 403 status."""
        err = AuthorizationError()
        assert err.status_code == 403
        assert err.message == "Access denied. Insufficient permissions."

    def test_not_found_error(self) -> None:
        """NotFoundError should have 404 status."""
        err = NotFoundError("Entry not found")
        assert err.status_code == 404
        assert err.message == "Entry not found"

    def test_not_found_error_defaults(self) -> None:
        """NotFoundError with no args should use defaults."""
        err = NotFoundError()
        assert err.status_code == 404
        assert err.message == "Resource not found."

    def test_conflict_error(self) -> None:
        """ConflictError should have 409 status."""
        err = ConflictError("Entry already approved")
        assert err.status_code == 409
        assert err.message == "Entry already approved"

    def test_conflict_error_defaults(self) -> None:
        """ConflictError with no args should use defaults."""
        err = ConflictError()
        assert err.status_code == 409
        assert err.message == "Operation conflicts with current resource state."

    def test_all_errors_inherit_from_app_error(self) -> None:
        """All error types should inherit from AppError and Exception."""
        errors = [
            ValidationError(),
            AuthenticationError(),
            AuthorizationError(),
            NotFoundError(),
            ConflictError(),
        ]
        for err in errors:
            assert isinstance(err, AppError)
            assert isinstance(err, Exception)
