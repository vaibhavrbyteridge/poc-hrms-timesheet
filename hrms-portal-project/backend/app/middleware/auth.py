"""JWT authentication and role-based access control middleware.

Validates JWT tokens, extracts user roles, and enforces role-based access.
- Invalid/expired/missing JWT → 401
- Missing/unrecognised role or insufficient permissions → 403
(Req 13.1, 13.2, 13.3, 13.4, 13.5)
"""

import logging
from datetime import datetime, timezone

from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.middleware.logging import get_correlation_id

logger = logging.getLogger("app.middleware.auth")

# Paths that don't require authentication
PUBLIC_PATHS = {
    "/api/health",
    "/api/auth/login",
    "/api/docs",
    "/api/openapi.json",
    "/api/redoc",
    "/api/teams/messages",  # Teams webhook has its own auth
    # Microsoft OAuth redirect endpoints — the browser hits these during the
    # sign-in dance without an HRMS Authorization header. The HRMS user id is
    # carried in the signed OAuth `state` param instead.
    "/api/microsoft/auth/login",
    "/api/microsoft/auth/callback",
}

# Paths that require admin role
# Covers: user management, audit logs, compliance reports (Req 13.3)
ADMIN_PATHS = {
    "/api/audit/logs",
    "/api/users",
    "/api/compliance/reports",
}

# Paths under ADMIN_PATHS that are accessible to any authenticated user
# /api/users/me returns the current user's own profile (Req 2.1)
ADMIN_PATH_EXCEPTIONS = {
    "/api/users/me",
}

# Valid roles
VALID_ROLES = {"user", "admin"}


class JwtAuthMiddleware(BaseHTTPMiddleware):
    """Middleware for JWT token validation and user extraction.

    - Validates the JWT signature and expiry
    - Extracts user_id and role from token claims
    - Sets user_id and role on request.state for downstream use
    - Returns 401 for invalid, expired, or missing tokens on protected endpoints
    """

    def __init__(self, app, jwt_secret_key: str, jwt_algorithm: str = "HS256") -> None:
        super().__init__(app)
        self.jwt_secret_key = jwt_secret_key
        self.jwt_algorithm = jwt_algorithm

    def _is_public_path(self, path: str) -> bool:
        """Check if the path is publicly accessible without authentication."""
        # Exact match
        if path in PUBLIC_PATHS:
            return True
        # Prefix match for nested public paths
        for public_path in PUBLIC_PATHS:
            if path.startswith(public_path + "/"):
                return True
        return False

    def _extract_token(self, request: Request) -> str | None:
        """Extract Bearer token from Authorization header."""
        auth_header = request.headers.get("authorization")
        if not auth_header:
            return None
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return None
        return parts[1]

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Skip authentication for public paths and OPTIONS (preflight)
        if self._is_public_path(request.url.path) or request.method == "OPTIONS":
            return await call_next(request)

        token = self._extract_token(request)

        if not token:
            return self._unauthorized_response("Authentication required. No token provided.")

        try:
            payload = jwt.decode(
                token,
                self.jwt_secret_key,
                algorithms=[self.jwt_algorithm],
            )
        except JWTError as exc:
            logger.warning(f"JWT validation failed: {exc}")
            return self._unauthorized_response("Invalid or expired token.")

        # Check token expiry explicitly
        exp = payload.get("exp")
        if exp is not None:
            exp_datetime = datetime.fromtimestamp(exp, tz=timezone.utc)
            if datetime.now(tz=timezone.utc) > exp_datetime:
                return self._unauthorized_response("Token has expired.")

        # Extract user information from claims
        user_id = payload.get("sub")
        role = payload.get("role")

        if not user_id:
            return self._unauthorized_response("Invalid token: missing user identifier.")

        # Set user info on request state for downstream middleware and route handlers
        request.state.user_id = user_id
        request.state.role = role

        return await call_next(request)

    def _unauthorized_response(self, message: str) -> JSONResponse:
        """Return a 401 unauthorized response."""
        correlation_id = get_correlation_id()
        return JSONResponse(
            status_code=401,
            content={
                "detail": message,
                "correlation_id": correlation_id,
                "errors": [],
            },
        )


class RoleCheckMiddleware(BaseHTTPMiddleware):
    """Middleware for role-based access control.

    - Checks that the user's role is valid (user or admin)
    - Enforces admin-only access on restricted endpoints
    - Returns 403 for insufficient permissions or invalid roles
    """

    def _is_admin_path(self, path: str) -> bool:
        """Check if the path requires admin role.

        Excludes paths in ADMIN_PATH_EXCEPTIONS which are accessible
        to any authenticated user (e.g. /api/users/me).
        """
        # Check if path is explicitly excepted from admin restriction
        if path in ADMIN_PATH_EXCEPTIONS:
            return False
        for exception_path in ADMIN_PATH_EXCEPTIONS:
            if path.startswith(exception_path + "/"):
                return False

        # Check if path matches an admin-restricted pattern
        for admin_path in ADMIN_PATHS:
            if path == admin_path or path.startswith(admin_path + "/"):
                return True
        return False

    def _is_public_path(self, path: str) -> bool:
        """Check if the path is publicly accessible."""
        if path in PUBLIC_PATHS:
            return True
        for public_path in PUBLIC_PATHS:
            if path.startswith(public_path + "/"):
                return True
        return False

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Skip role check for public paths and OPTIONS
        if self._is_public_path(request.url.path) or request.method == "OPTIONS":
            return await call_next(request)

        # Get role from request state (set by JwtAuthMiddleware)
        role = getattr(request.state, "role", None)

        # Check for missing or unrecognised role
        if role is None or role not in VALID_ROLES:
            return self._forbidden_response(
                "Access denied. Invalid or missing role."
            )

        # Check admin-only paths
        if self._is_admin_path(request.url.path) and role != "admin":
            return self._forbidden_response(
                "Access denied. Insufficient permissions."
            )

        return await call_next(request)

    def _forbidden_response(self, message: str) -> JSONResponse:
        """Return a 403 forbidden response."""
        correlation_id = get_correlation_id()
        return JSONResponse(
            status_code=403,
            content={
                "detail": message,
                "correlation_id": correlation_id,
                "errors": [],
            },
        )
