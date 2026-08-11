"""
EntraAdapter - Handles authentication with Entra ID (Azure AD) or mock.
Provides OAuth2 flow, token management, and user info retrieval.
"""
import os
from typing import Optional
import httpx


class EntraAdapter:
    """
    Adapter for Microsoft Entra ID (Azure AD) authentication.
    Manages OAuth2 authorization flow, token exchange, and validation.
    Can be pointed at mock or real Entra ID endpoints.
    """

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or os.getenv("ENTRA_URL", "http://localhost:8002")
        self.client_id = os.getenv("ENTRA_CLIENT_ID", "mock-client-id")
        self.client_secret = os.getenv("ENTRA_CLIENT_SECRET", "mock-client-secret")
        self.redirect_uri = os.getenv("ENTRA_REDIRECT_URI", "http://localhost:3000/auth/callback")
        self._client = httpx.AsyncClient(timeout=30.0)

    def get_authorization_url(self, state: Optional[str] = None, scope: str = "openid profile email") -> str:
        """Build the authorization URL for OAuth2 login."""
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": scope,
            "state": state or "default-state",
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{self.base_url}/oauth2/authorize?{query}"

    async def exchange_code_for_token(self, code: str) -> dict:
        """Exchange authorization code for access/refresh tokens."""
        payload = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
        }

        response = await self._client.post(
            f"{self.base_url}/oauth2/token",
            data=payload,
        )
        response.raise_for_status()
        return response.json()

    async def refresh_token(self, refresh_token: str) -> dict:
        """Refresh an expired access token."""
        payload = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token,
        }

        response = await self._client.post(
            f"{self.base_url}/oauth2/token",
            data=payload,
        )
        response.raise_for_status()
        return response.json()

    async def get_user_info(self, access_token: str) -> dict:
        """Get user profile from the userinfo endpoint."""
        response = await self._client.get(
            f"{self.base_url}/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()

    async def validate_token(self, token: str) -> dict:
        """Validate an access token and return claims."""
        response = await self._client.post(
            f"{self.base_url}/oauth2/validate",
            json={"token": token},
        )
        if response.status_code == 200:
            return response.json()
        return {"valid": False, "error": "Token validation failed"}

    async def logout(self, token: str) -> bool:
        """Invalidate a session token."""
        try:
            response = await self._client.post(
                f"{self.base_url}/oauth2/logout",
                json={"token": token},
            )
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()
