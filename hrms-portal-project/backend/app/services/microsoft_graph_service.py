"""Microsoft Graph delegated-OAuth client service.

This is the single, real integration point with Microsoft Entra ID + Microsoft
Graph for the HRMS portal. It implements the OAuth2 authorization-code flow
(delegated permissions) and thin wrappers around the Graph endpoints the POC
needs:

- GET /me                — signed-in user's profile
- GET /me/calendarView   — calendar events for a date range
- GET /me/messages       — Outlook mail
- GET /me/messages/{id}/attachments — email attachments

Security / privacy:
- Tokens (access + refresh) are persisted per HRMS user in the
  ``users.ms_graph_token_encrypted`` column as a JSON bundle. For this POC the
  value is stored as-is (NOT encrypted). Proper encryption-at-rest is documented
  as remaining work.
- Access tokens, refresh tokens, and the client secret are NEVER logged.
- The Microsoft token always represents the currently signed-in Microsoft user
  (``/me``). The LLM cannot choose which mailbox/calendar to read.
"""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

import httpx
import msal

from app.config import Settings

logger = logging.getLogger("app.services.microsoft_graph")

REQUEST_TIMEOUT_SECONDS = 20

# Scopes MSAL manages itself and rejects if passed explicitly. MSAL always
# requests these for delegated flows, so we filter them out of our scope list.
_RESERVED_SCOPES = {"openid", "profile", "offline_access"}


class GraphAuthError(Exception):
    """Raised when Microsoft authentication is missing, expired, or invalid.

    Signals that the user must (re-)connect their Microsoft account. The app
    must NOT fall back to mock data on this error.
    """


class GraphApiError(Exception):
    """Raised for non-auth Graph API failures (network, throttling, 4xx/5xx)."""


class GraphNotConnectedError(GraphAuthError):
    """Raised when the HRMS user has no stored Microsoft token at all."""


@dataclass
class GraphToken:
    """A stored delegated-OAuth token bundle for one HRMS user."""

    access_token: str
    refresh_token: Optional[str]
    expires_at: datetime  # UTC
    account_email: Optional[str] = None
    account_name: Optional[str] = None

    def is_expired(self, skew_seconds: int = 120) -> bool:
        return datetime.now(timezone.utc) >= (
            self.expires_at - timedelta(seconds=skew_seconds)
        )

    def to_json(self) -> str:
        return json.dumps(
            {
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "expires_at": self.expires_at.astimezone(timezone.utc).isoformat(),
                "account_email": self.account_email,
                "account_name": self.account_name,
            }
        )

    @classmethod
    def from_json(cls, raw: str) -> "GraphToken":
        data = json.loads(raw)
        return cls(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            account_email=data.get("account_email"),
            account_name=data.get("account_name"),
        )


class MicrosoftGraphService:
    """Delegated-OAuth client for Microsoft Graph.

    Stateless with respect to a single request; token persistence is delegated
    to the caller via ``load_token``/``save_token`` callbacks so this service
    stays free of a hard dependency on the DB session lifecycle.
    """

    def __init__(
        self,
        settings: Settings,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client
        self._msal_app: Optional[msal.ConfidentialClientApplication] = None

    # ------------------------------------------------------------------ #
    # HTTP + MSAL helpers
    # ------------------------------------------------------------------ #
    @property
    def http_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS)
            )
        return self._http_client

    def _msal_scopes(self) -> list[str]:
        """Scopes to pass to MSAL, excluding the reserved ones MSAL adds itself.

        MSAL always requests openid/profile/offline_access for delegated flows
        and raises if they are passed explicitly. offline_access can stay in our
        config (it documents intent + enables refresh tokens) but must be
        stripped here.
        """
        return [
            s for s in self.settings.ms_graph_scopes_list
            if s.lower() not in _RESERVED_SCOPES
        ]

    def _get_msal_app(self) -> msal.ConfidentialClientApplication:
        if self._msal_app is None:
            self._msal_app = msal.ConfidentialClientApplication(
                client_id=self.settings.ms_graph_client_id,
                client_credential=self.settings.ms_graph_client_secret,
                authority=self.settings.ms_graph_authority,
            )
        return self._msal_app

    # ------------------------------------------------------------------ #
    # OAuth authorization-code flow
    # ------------------------------------------------------------------ #
    def build_authorization_url(self, state: str) -> str:
        """Build the Microsoft login URL to redirect the user to (STEP 1)."""
        app = self._get_msal_app()
        return app.get_authorization_request_url(
            scopes=self._msal_scopes(),
            state=state,
            redirect_uri=self.settings.ms_graph_redirect_uri,
        )

    def exchange_code_for_token(self, code: str) -> GraphToken:
        """Exchange the auth code for tokens (STEP 2, in the callback).

        MSAL calls are synchronous; keep this method sync and run it in a
        thread from async callers if needed. For a POC the blocking call in the
        callback handler is acceptable.
        """
        app = self._get_msal_app()
        result = app.acquire_token_by_authorization_code(
            code=code,
            scopes=self._msal_scopes(),
            redirect_uri=self.settings.ms_graph_redirect_uri,
        )
        return self._token_from_msal_result(result)

    def refresh_token(self, token: GraphToken) -> GraphToken:
        """Use the refresh token to obtain a fresh access token."""
        if not token.refresh_token:
            raise GraphAuthError(
                "No refresh token available. The user must reconnect Microsoft."
            )
        app = self._get_msal_app()
        result = app.acquire_token_by_refresh_token(
            refresh_token=token.refresh_token,
            scopes=self._msal_scopes(),
        )
        refreshed = self._token_from_msal_result(result)
        # Preserve previously captured account info if the refresh omits it.
        refreshed.account_email = refreshed.account_email or token.account_email
        refreshed.account_name = refreshed.account_name or token.account_name
        # Some IdPs do not return a new refresh token; keep the old one.
        if not refreshed.refresh_token:
            refreshed.refresh_token = token.refresh_token
        return refreshed

    def _token_from_msal_result(self, result: dict[str, Any]) -> GraphToken:
        if "access_token" not in result:
            # Never log the raw result (may carry sensitive hints); log codes only.
            error = result.get("error", "unknown_error")
            desc = result.get("error_description", "")
            # Strip anything token-like defensively; we only surface the code.
            logger.warning("Microsoft token acquisition failed: %s", error)
            raise GraphAuthError(
                f"Microsoft authentication failed ({error}). "
                f"{desc.splitlines()[0] if desc else ''}".strip()
            )

        expires_in = int(result.get("expires_in", 3600))
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        account_email = None
        account_name = None
        claims = result.get("id_token_claims") or {}
        if claims:
            account_email = (
                claims.get("preferred_username")
                or claims.get("email")
                or claims.get("upn")
            )
            account_name = claims.get("name")

        return GraphToken(
            access_token=result["access_token"],
            refresh_token=result.get("refresh_token"),
            expires_at=expires_at,
            account_email=account_email,
            account_name=account_name,
        )

    async def ensure_valid_token(
        self, token: GraphToken
    ) -> tuple[GraphToken, bool]:
        """Return a valid token, refreshing if needed.

        Returns (token, refreshed) where ``refreshed`` indicates the caller
        should persist the updated token.
        """
        if not token.is_expired():
            return token, False
        logger.info("Microsoft access token expired; refreshing via refresh_token")
        refreshed = self.refresh_token(token)
        return refreshed, True

    # ------------------------------------------------------------------ #
    # Graph API calls (delegated /me)
    # ------------------------------------------------------------------ #
    async def _graph_get(
        self, token: GraphToken, path: str, params: Optional[dict] = None
    ) -> dict:
        url = f"{self.settings.ms_graph_base_url.rstrip('/')}{path}"
        headers = {
            "Authorization": f"Bearer {token.access_token}",
            "Accept": "application/json",
            "Prefer": 'outlook.timezone="UTC"',
        }
        try:
            resp = await self.http_client.get(url, params=params, headers=headers)
        except httpx.TimeoutException as e:
            raise GraphApiError(f"Microsoft Graph request timed out: {e}") from e
        except httpx.RequestError as e:
            raise GraphApiError(f"Cannot reach Microsoft Graph: {e}") from e

        if resp.status_code == 401:
            raise GraphAuthError(
                "Microsoft Graph returned 401 Unauthorized. The token is invalid "
                "or expired; reconnect Microsoft."
            )
        if resp.status_code == 403:
            raise GraphAuthError(
                "Microsoft Graph returned 403 Forbidden. A required delegated "
                "permission (e.g. Calendars.Read or Mail.Read) may be missing or "
                "not consented."
            )
        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "?")
            raise GraphApiError(
                f"Microsoft Graph throttled the request (429). Retry-After={retry_after}s."
            )
        if resp.status_code >= 400:
            # Truncate body to avoid leaking large/sensitive payloads into logs.
            raise GraphApiError(
                f"Microsoft Graph error {resp.status_code}: {resp.text[:200]}"
            )
        return resp.json()

    async def get_me(self, token: GraphToken) -> dict:
        """GET /me — the signed-in Microsoft user's profile."""
        return await self._graph_get(token, "/me")

    async def get_calendar_view(
        self, token: GraphToken, start: date, end: date
    ) -> list[dict]:
        """GET /me/calendarView for [start, end] (inclusive)."""
        start_dt = datetime.combine(start, datetime.min.time()).isoformat()
        end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time()).isoformat()
        params = {
            "startDateTime": start_dt,
            "endDateTime": end_dt,
            "$select": "id,subject,start,end,attendees,isOnlineMeeting,onlineMeetingProvider,onlineMeeting",
            "$top": "100",
            "$orderby": "start/dateTime",
        }
        data = await self._graph_get(token, "/me/calendarView", params)
        return data.get("value", [])

    async def get_messages(
        self,
        token: GraphToken,
        start: date,
        end: date,
        top: int = 50,
    ) -> list[dict]:
        """GET /me/messages filtered by receivedDateTime in [start, end]."""
        start_dt = datetime.combine(start, datetime.min.time())
        end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())
        # Graph expects ISO 8601 with Z for UTC in $filter.
        start_iso = start_dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        end_iso = end_dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = {
            "$filter": f"receivedDateTime ge {start_iso} and receivedDateTime lt {end_iso}",
            "$select": "id,subject,from,toRecipients,receivedDateTime,bodyPreview,body,webLink,hasAttachments",
            "$top": str(min(max(top, 1), 100)),
            "$orderby": "receivedDateTime desc",
        }
        data = await self._graph_get(token, "/me/messages", params)
        return data.get("value", [])

    async def get_message_attachments(
        self, token: GraphToken, message_id: str
    ) -> list[dict]:
        """GET /me/messages/{id}/attachments including file content bytes.

        Returns a list of normalized attachment dicts. File content is returned
        as raw bytes under ``content_bytes`` when available (fileAttachment).
        """
        data = await self._graph_get(
            token, f"/me/messages/{message_id}/attachments"
        )
        attachments: list[dict] = []
        for att in data.get("value", []):
            odata_type = att.get("@odata.type", "")
            normalized = {
                "id": att.get("id"),
                "name": att.get("name"),
                "content_type": att.get("contentType"),
                "size": att.get("size"),
                "is_inline": att.get("isInline", False),
                "odata_type": odata_type,
                "content_bytes": None,
            }
            # #microsoft.graph.fileAttachment carries base64 contentBytes.
            raw_b64 = att.get("contentBytes")
            if raw_b64:
                try:
                    normalized["content_bytes"] = base64.b64decode(raw_b64)
                except Exception:  # noqa: BLE001 - defensive, keep metadata only
                    logger.warning(
                        "Failed to decode attachment content for message=%s",
                        message_id,
                    )
            attachments.append(normalized)
        return attachments
