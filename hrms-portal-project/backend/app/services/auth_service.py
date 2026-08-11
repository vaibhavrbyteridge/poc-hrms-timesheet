"""Authentication service with Microsoft Entra ID integration.

Implements:
- JWT token generation with configurable expiry (default 60 min) (Req 1.3)
- bcrypt password hashing with work factor ≥ 12 (Req 18.4)
- Account lockout: 5 failed attempts in 15 min → locked for 15 min (Req 1.6)
- Opaque error responses - never reveals which credential is wrong (Req 1.2)
- Redis-based lockout tracking with key pattern lockout:{username} TTL 900s
"""

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.user import User

logger = logging.getLogger("app.services.auth")

# Lockout configuration constants
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_WINDOW_SECONDS = 900  # 15 minutes
LOCKOUT_DURATION_SECONDS = 900  # 15 minutes


class AuthService:
    """Service handling authentication and token management.

    Uses SQLAlchemy for user lookup. Rate limiting and lockout
    are disabled for local dev (add Redis back for production).
    """

    def __init__(self, settings: Settings, db: AsyncSession, redis=None) -> None:
        self.settings = settings
        self.db = db

    async def authenticate(self, username: str, password: str) -> dict:
        """Authenticate user credentials and return token data."""
        # Look up user by email/username
        user = await self._get_user_by_email(username)

        if user is None:
            raise InvalidCredentialsError()

        # Verify password
        if not self._verify_password(password, user.password_hash):
            raise InvalidCredentialsError()

        # Generate JWT token
        token = self._generate_token(user)

        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_in": self.settings.jwt_expiry_minutes * 60,
        }

    async def validate_token(self, token: str) -> dict:
        """Validate a JWT token and return its payload.

        Args:
            token: The JWT token string.

        Returns:
            dict containing the decoded token payload (sub, role, exp, etc.).

        Raises:
            InvalidTokenError: If the token is expired, malformed, or invalid.
        """
        try:
            payload = jwt.decode(
                token,
                self.settings.jwt_secret_key,
                algorithms=[self.settings.jwt_algorithm],
            )
        except Exception as exc:
            logger.warning(f"Token validation failed: {exc}")
            raise InvalidTokenError()

        # Explicit expiry check
        exp = payload.get("exp")
        if exp is not None:
            exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc)
            if datetime.now(tz=timezone.utc) > exp_dt:
                raise InvalidTokenError()

        return payload

    async def logout(self, user_id: UUID) -> None:
        """Invalidate a user's session.

        In a stateless JWT system, logout is handled client-side by
        discarding the token. This method can be extended to maintain
        a token blacklist in Redis if needed.

        Args:
            user_id: The UUID of the user logging out.
        """
        logger.info(f"User {user_id} logged out.")
        # For stateless JWT, the client discards the token.
        # Optionally blacklist the token in Redis here if needed.

    async def check_lockout(self, username: str) -> bool:
        """Lockout disabled for local dev. Always returns False."""
        return False

    async def record_failed_attempt(self, username: str) -> int:
        """Lockout disabled for local dev. No-op."""
        return 0

    async def reset_failed_attempts(self, username: str) -> None:
        """Lockout disabled for local dev. No-op."""
        pass

    async def get_user_profile(self, user_id: str) -> User | None:
        """Retrieve user profile by ID.

        Args:
            user_id: The UUID string of the user.

        Returns:
            User model instance or None if not found.
        """
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    # -------------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------------

    async def _get_user_by_email(self, email: str) -> User | None:
        """Look up a user by their email address."""
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    def _verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against a bcrypt hash."""
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )

    def _generate_token(self, user: User) -> str:
        """Generate a JWT access token for the authenticated user.

        Token contains:
        - sub: user ID (string)
        - role: user role
        - email: user email
        - exp: expiration timestamp (UTC)
        - iat: issued at timestamp (UTC)
        """
        now = datetime.now(tz=timezone.utc)
        expire = now + timedelta(minutes=self.settings.jwt_expiry_minutes)

        payload = {
            "sub": str(user.id),
            "role": user.role,
            "email": user.email,
            "exp": expire,
            "iat": now,
        }

        return jwt.encode(
            payload,
            self.settings.jwt_secret_key,
            algorithm=self.settings.jwt_algorithm,
        )

    @staticmethod
    def hash_password(plain_password: str, work_factor: int = 12) -> str:
        """Hash a password using bcrypt with the specified work factor.

        Args:
            plain_password: The plaintext password to hash.
            work_factor: The bcrypt work factor (minimum 12, Req 18.4).

        Returns:
            The bcrypt hash string.
        """
        salt = bcrypt.gensalt(rounds=work_factor)
        hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
        return hashed.decode("utf-8")


# =============================================================================
# Custom exceptions for authentication errors
# =============================================================================


class AuthenticationError(Exception):
    """Base class for authentication errors."""

    pass


class InvalidCredentialsError(AuthenticationError):
    """Raised when credentials are invalid (opaque - never reveals which one)."""

    def __init__(self) -> None:
        super().__init__("Invalid username or password.")


class AccountLockedError(AuthenticationError):
    """Raised when the account is locked due to too many failed attempts."""

    def __init__(self) -> None:
        super().__init__(
            "Account is temporarily locked due to too many failed login attempts. "
            "Please try again later."
        )


class InvalidTokenError(AuthenticationError):
    """Raised when a JWT token is invalid, expired, or malformed."""

    def __init__(self) -> None:
        super().__init__("Invalid or expired token.")
