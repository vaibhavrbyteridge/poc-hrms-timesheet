"""CORS middleware with configurable allowed origins.

Omits CORS headers entirely for requests from disallowed origins,
preventing browsers from accessing the response (Req 18.3).
"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class CorsMiddleware(BaseHTTPMiddleware):
    """Custom CORS middleware that omits CORS headers for disallowed origins.

    Unlike standard CORS middleware that responds with error codes,
    this implementation simply omits the Access-Control-Allow-Origin header
    for requests from origins not in the allowed list. The browser will
    then block the response on the client side.

    For preflight (OPTIONS) requests from allowed origins, it responds with
    appropriate CORS headers. For disallowed origins, it returns a plain
    200 with no CORS headers.
    """

    def __init__(self, app, allowed_origins: list[str]) -> None:
        super().__init__(app)
        self.allowed_origins = set(allowed_origins)

    def _is_origin_allowed(self, origin: str | None) -> bool:
        """Check if the given origin is in the allowed list."""
        if origin is None:
            return False
        return origin in self.allowed_origins

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        origin = request.headers.get("origin")

        # Handle preflight OPTIONS requests
        if request.method == "OPTIONS" and origin:
            if self._is_origin_allowed(origin):
                response = Response(status_code=200)
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Methods"] = (
                    "GET, POST, PUT, DELETE, OPTIONS, PATCH"
                )
                response.headers["Access-Control-Allow-Headers"] = (
                    "Authorization, Content-Type, X-Correlation-ID"
                )
                response.headers["Access-Control-Allow-Credentials"] = "true"
                response.headers["Access-Control-Max-Age"] = "600"
                return response
            else:
                # Disallowed origin: respond with 200 but no CORS headers
                return Response(status_code=200)

        # Process the actual request
        response = await call_next(request)

        # Only add CORS headers if origin is allowed
        if origin and self._is_origin_allowed(origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Expose-Headers"] = "X-Correlation-ID"

        # If origin is not allowed, CORS headers are omitted entirely

        return response
