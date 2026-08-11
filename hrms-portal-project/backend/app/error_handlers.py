"""Global exception handlers for the FastAPI application.

Catches all unhandled exceptions and AppError subclasses, returning structured
error responses with correlation_id. Never exposes stack traces, file paths,
or implementation details to clients (Req 16.3, 16.5).
"""

import logging
import traceback
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.exceptions import AppError, ValidationError
from app.middleware.logging import get_correlation_id

logger = logging.getLogger("app.error_handlers")


def _get_request_correlation_id(request: Request) -> str:
    """Get the correlation ID from request state or context, generating one if needed.

    The correlation_id is normally set by CorrelationIdMiddleware. In edge cases
    where exception handling occurs after the context var has been reset, we
    fall back to the request state or generate a new ID.
    """
    # Try context variable first
    cid = get_correlation_id()
    if cid:
        return cid
    # Fall back to request state
    cid = getattr(request.state, "correlation_id", None)
    if cid:
        return cid
    # Generate a new one as a last resort
    return str(uuid.uuid4())


def register_exception_handlers(app: FastAPI) -> None:
    """Register all global exception handlers on the FastAPI app."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        """Handle application-specific errors with appropriate status codes."""
        correlation_id = _get_request_correlation_id(request)

        # Log the error with full details for debugging
        logger.warning(
            "Application error: %s (status=%d)",
            exc.message,
            exc.status_code,
            extra={
                "extra_data": {
                    "error_type": type(exc).__name__,
                    "status_code": exc.status_code,
                    "details": exc.details,
                    "correlation_id": correlation_id,
                }
            },
        )

        content: dict = {
            "detail": exc.message,
            "correlation_id": correlation_id,
        }

        # Include field errors for validation errors
        if isinstance(exc, ValidationError) and exc.field_errors:
            content["errors"] = exc.field_errors
        else:
            content["errors"] = []

        return JSONResponse(
            status_code=exc.status_code,
            content=content,
        )

    @app.exception_handler(RequestValidationError)
    async def pydantic_validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Handle Pydantic/FastAPI request validation errors (→ 422)."""
        correlation_id = _get_request_correlation_id(request)

        # Transform Pydantic errors into our standard format
        field_errors = []
        for error in exc.errors():
            loc = error.get("loc", [])
            # Skip the first element if it's "body", "query", or "path"
            field_path = ".".join(str(part) for part in loc if part not in ("body", "query", "path"))
            field_errors.append({
                "field": field_path or "unknown",
                "message": error.get("msg", "Invalid value"),
                "type": error.get("type", "value_error"),
            })

        logger.info(
            "Request validation failed: %d field(s) invalid",
            len(field_errors),
            extra={
                "extra_data": {
                    "field_errors": field_errors,
                    "correlation_id": correlation_id,
                }
            },
        )

        return JSONResponse(
            status_code=422,
            content={
                "detail": "Validation failed.",
                "correlation_id": correlation_id,
                "errors": field_errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch-all handler for unhandled exceptions.

        Returns a generic 500 response with correlation_id. Never exposes
        stack traces, file paths, or implementation details (Req 16.3, 16.5).
        Logs full exception details including stack trace for debugging (Req 16.4).
        """
        correlation_id = _get_request_correlation_id(request)

        # Log full details including stack trace for internal debugging
        logger.error(
            "Unhandled exception: %s: %s",
            type(exc).__name__,
            str(exc),
            extra={
                "extra_data": {
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                    "stack_trace": traceback.format_exc(),
                    "correlation_id": correlation_id,
                    "path": str(request.url.path),
                    "method": request.method,
                }
            },
        )

        # Return generic message - never expose internal details
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An internal error occurred. Please try again later.",
                "correlation_id": correlation_id,
                "errors": [],
            },
        )
