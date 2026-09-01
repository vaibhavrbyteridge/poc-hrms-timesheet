"""Input sanitisation middleware.

Detects and rejects requests containing script tags, SQL injection patterns,
and other potentially malicious content. Returns 422 for malicious input (Req 18.6).
"""

import logging
import re

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.middleware.logging import get_correlation_id

logger = logging.getLogger("app.middleware.security")

# Patterns that indicate potential malicious input
SCRIPT_TAG_PATTERNS = [
    re.compile(r"<\s*script[^>]*>", re.IGNORECASE),
    re.compile(r"</\s*script\s*>", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"on\w+\s*=\s*[\"']", re.IGNORECASE),  # event handlers like onclick=""
    re.compile(r"<\s*iframe[^>]*>", re.IGNORECASE),
    re.compile(r"<\s*embed[^>]*>", re.IGNORECASE),
    re.compile(r"<\s*object[^>]*>", re.IGNORECASE),
]

SQL_INJECTION_PATTERNS = [
    re.compile(r"(\b(UNION|SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|EXEC|EXECUTE)\b\s+.*(FROM|INTO|TABLE|SET|WHERE|DATABASE))", re.IGNORECASE),
    re.compile(r";\s*(DROP|DELETE|INSERT|UPDATE|ALTER)\s+", re.IGNORECASE),
    re.compile(r"'\s*(OR|AND)\s+['\"]\s*=\s*['\"]", re.IGNORECASE),
    re.compile(r"'\s*(OR|AND)\s+\d+\s*=\s*\d+", re.IGNORECASE),
    re.compile(r"--\s*$", re.MULTILINE),
    re.compile(r"/\*.*?\*/", re.DOTALL),
    re.compile(r";\s*--", re.IGNORECASE),
    re.compile(r"'\s*;\s*--", re.IGNORECASE),
]

# Paths that should skip sanitisation (e.g., health check)
SKIP_PATHS = {"/api/health", "/api/docs", "/api/openapi.json", "/api/redoc"}


def _check_malicious_content(content: str) -> str | None:
    """Check if content contains malicious patterns.

    Returns the type of attack detected, or None if clean.
    """
    for pattern in SCRIPT_TAG_PATTERNS:
        if pattern.search(content):
            return "script_injection"

    for pattern in SQL_INJECTION_PATTERNS:
        if pattern.search(content):
            return "sql_injection"

    return None


class InputSanitisationMiddleware(BaseHTTPMiddleware):
    """Middleware that inspects request bodies and query parameters for malicious content.

    Checks for:
    - Script tags and XSS vectors
    - SQL injection patterns

    Returns 422 with an error message for any request containing malicious input.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Skip sanitisation for certain paths
        if request.url.path in SKIP_PATHS:
            return await call_next(request)

        # Skip for methods that typically don't have a body
        if request.method in ("GET", "HEAD", "OPTIONS"):
            # Still check query parameters
            query_string = str(request.url.query)
            if query_string:
                attack_type = _check_malicious_content(query_string)
                if attack_type:
                    return self._reject_request(attack_type)
            return await call_next(request)

        # Check query parameters
        query_string = str(request.url.query)
        if query_string:
            attack_type = _check_malicious_content(query_string)
            if attack_type:
                return self._reject_request(attack_type)

        # Check request body for POST/PUT/PATCH/DELETE
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            # Skip body scanning for file uploads / binary payloads. Multipart
            # and non-text bodies (e.g. an uploaded PDF) contain binary bytes
            # that trigger false positives against the XSS/SQL text patterns,
            # and reading the stream here would also consume the upload before
            # the endpoint can read the file. Such endpoints validate their own
            # content (e.g. PDF text is extracted, never executed).
            content_type = (request.headers.get("content-type") or "").lower()
            if content_type.startswith("multipart/form-data") or (
                content_type
                and not content_type.startswith("application/json")
                and not content_type.startswith("application/x-www-form-urlencoded")
                and not content_type.startswith("text/")
            ):
                return await call_next(request)

            try:
                body = await request.body()
                if body:
                    body_text = body.decode("utf-8", errors="ignore")
                    attack_type = _check_malicious_content(body_text)
                    if attack_type:
                        return self._reject_request(attack_type)
            except Exception as exc:
                logger.warning(f"Failed to read request body for sanitisation: {exc}")

        return await call_next(request)

    def _reject_request(self, attack_type: str) -> JSONResponse:
        """Return a 422 response for malicious input."""
        correlation_id = get_correlation_id()
        logger.warning(
            f"Malicious input detected: {attack_type}",
            extra={
                "extra_data": {
                    "attack_type": attack_type,
                    "correlation_id": correlation_id,
                }
            },
        )
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Invalid input detected. Request rejected.",
                "correlation_id": correlation_id,
                "errors": [
                    {
                        "field": "body",
                        "value_type": "string",
                        "message": f"Request contains potentially malicious content ({attack_type})",
                    }
                ],
            },
        )
