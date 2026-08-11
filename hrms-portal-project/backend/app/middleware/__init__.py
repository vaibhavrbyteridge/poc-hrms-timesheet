"""Middleware package for the AI Timesheet Compliance Assistant.

Middleware pipeline order:
Request → CORS → Correlation ID → Input Sanitiser → JWT Auth → Role Check → Route Handler → Response
"""

from app.middleware.auth import JwtAuthMiddleware, RoleCheckMiddleware
from app.middleware.cors import CorsMiddleware
from app.middleware.logging import (
    CorrelationIdMiddleware,
    get_correlation_id,
    setup_structured_logging,
)
from app.middleware.security import InputSanitisationMiddleware

__all__ = [
    "CorsMiddleware",
    "CorrelationIdMiddleware",
    "InputSanitisationMiddleware",
    "JwtAuthMiddleware",
    "RoleCheckMiddleware",
    "get_correlation_id",
    "setup_structured_logging",
]
