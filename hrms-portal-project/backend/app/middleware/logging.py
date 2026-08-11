"""Correlation ID generation and structured JSON logging middleware.

Generates a UUID v4 correlation ID for each request and attaches it to all log entries.
The correlation ID is included in error responses for tracing (Req 16.4, 16.5).
"""

import json
import logging
import time
import uuid
from contextvars import ContextVar
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

# Context variable to hold the current request's correlation ID
correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="")


def get_correlation_id() -> str:
    """Get the current request's correlation ID from context."""
    return correlation_id_var.get()


class StructuredJsonFormatter(logging.Formatter):
    """JSON formatter that includes correlation ID in every log entry."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": correlation_id_var.get(""),
        }

        if record.exc_info and record.exc_info[0] is not None:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Include any extra fields
        if hasattr(record, "extra_data"):
            log_entry.update(record.extra_data)

        return json.dumps(log_entry)


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Middleware that generates a correlation ID (UUID v4) per request.

    - Generates a unique correlation ID for each incoming request
    - Stores it in a context variable accessible throughout the request lifecycle
    - Adds it to the response headers as X-Correlation-ID
    - Logs request/response details in structured JSON format
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Generate a UUID v4 correlation ID
        request_correlation_id = str(uuid.uuid4())

        # Store in context variable for access throughout request lifecycle
        token = correlation_id_var.set(request_correlation_id)

        # Store on request state for easy access in route handlers
        request.state.correlation_id = request_correlation_id

        logger = logging.getLogger("app.request")

        # Log incoming request
        start_time = time.time()
        logger.info(
            f"{request.method} {request.url.path} started",
            extra={
                "extra_data": {
                    "method": request.method,
                    "path": str(request.url.path),
                    "query": str(request.url.query),
                    "client_ip": request.client.host if request.client else "unknown",
                }
            },
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                f"{request.method} {request.url.path} failed: {type(exc).__name__}",
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": str(request.url.path),
                        "duration_ms": round(duration_ms, 2),
                        "error": str(exc),
                    }
                },
            )
            raise
        finally:
            # Reset context variable
            correlation_id_var.reset(token)

        # Add correlation ID to response headers
        response.headers["X-Correlation-ID"] = request_correlation_id

        # Log response
        duration_ms = (time.time() - start_time) * 1000
        logger.info(
            f"{request.method} {request.url.path} completed {response.status_code}",
            extra={
                "extra_data": {
                    "method": request.method,
                    "path": str(request.url.path),
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                }
            },
        )

        return response


def setup_structured_logging() -> None:
    """Configure logging for the application.

    In DEBUG mode: uses simple, readable terminal format.
    In production: uses structured JSON format with correlation IDs.
    """
    import os

    debug = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

    handler = logging.StreamHandler()

    if debug:
        # Simple readable format for development
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        ))
    else:
        # Structured JSON for production
        handler.setFormatter(StructuredJsonFormatter())

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers = [handler]

    # Set specific log levels
    logging.getLogger("app").setLevel(logging.DEBUG if debug else logging.INFO)
    logging.getLogger("uvicorn").setLevel(logging.INFO if debug else logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("langchain").setLevel(logging.WARNING)
