"""Tests for MicrosoftGraphService and OutlookMailService using mocked HTTP.

These tests do NOT require real Microsoft credentials. All Graph HTTP calls are
mocked. MSAL token acquisition is exercised via the internal result parser.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.services.microsoft_graph_service import (
    GraphApiError,
    GraphAuthError,
    GraphToken,
    MicrosoftGraphService,
)
from app.services.outlook_mail_service import OutlookMailService


@pytest.fixture
def settings():
    s = MagicMock()
    s.ms_graph_client_id = "client-id"
    s.ms_graph_client_secret = "client-secret"
    s.ms_graph_tenant_id = "tenant-id"
    s.ms_graph_base_url = "https://graph.microsoft.com/v1.0"
    s.ms_graph_scopes_list = ["User.Read", "Calendars.Read", "Mail.Read", "offline_access"]
    s.ms_graph_authority = "https://login.microsoftonline.com/tenant-id"
    return s


@pytest.fixture
def valid_token():
    return GraphToken(
        access_token="access-abc",
        refresh_token="refresh-abc",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        account_email="user@company.com",
        account_name="Test User",
    )


def _resp(status_code: int, json_body: dict | None = None, text: str = ""):
    r = MagicMock()
    r.status_code = status_code
    r.json.return_value = json_body or {}
    r.text = text
    r.headers = {}
    return r


class TestTokenSerialization:
    def test_roundtrip(self, valid_token):
        restored = GraphToken.from_json(valid_token.to_json())
        assert restored.access_token == valid_token.access_token
        assert restored.refresh_token == valid_token.refresh_token
        assert restored.account_email == "user@company.com"

    def test_is_expired(self):
        expired = GraphToken(
            access_token="a",
            refresh_token="r",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        assert expired.is_expired() is True


class TestResultParsing:
    def test_missing_access_token_raises(self, settings):
        svc = MicrosoftGraphService(settings=settings)
        with pytest.raises(GraphAuthError):
            svc._token_from_msal_result({"error": "invalid_grant", "error_description": "bad"})

    def test_parses_token_and_claims(self, settings):
        svc = MicrosoftGraphService(settings=settings)
        token = svc._token_from_msal_result(
            {
                "access_token": "tok",
                "refresh_token": "ref",
                "expires_in": 3600,
                "id_token_claims": {"preferred_username": "u@c.com", "name": "U C"},
            }
        )
        assert token.access_token == "tok"
        assert token.account_email == "u@c.com"
        assert token.account_name == "U C"


class TestGraphCalls:
    @pytest.mark.asyncio
    async def test_get_me(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(
            return_value=_resp(200, {"displayName": "T", "mail": "t@c.com"})
        )
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        me = await svc.get_me(valid_token)
        assert me["mail"] == "t@c.com"

    @pytest.mark.asyncio
    async def test_calendar_view_returns_value_list(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(
            return_value=_resp(200, {"value": [{"subject": "Sync", "isOnlineMeeting": True}]})
        )
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        events = await svc.get_calendar_view(valid_token, date.today(), date.today())
        assert len(events) == 1
        assert events[0]["isOnlineMeeting"] is True

    @pytest.mark.asyncio
    async def test_401_raises_auth_error(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(return_value=_resp(401))
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        with pytest.raises(GraphAuthError):
            await svc.get_me(valid_token)

    @pytest.mark.asyncio
    async def test_403_raises_auth_error(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(return_value=_resp(403))
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        with pytest.raises(GraphAuthError):
            await svc.get_calendar_view(valid_token, date.today(), date.today())

    @pytest.mark.asyncio
    async def test_429_raises_api_error(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(return_value=_resp(429))
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        with pytest.raises(GraphApiError):
            await svc.get_me(valid_token)

    @pytest.mark.asyncio
    async def test_network_error_raises_api_error(self, settings, valid_token):
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(side_effect=httpx.ConnectError("refused"))
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        with pytest.raises(GraphApiError):
            await svc.get_me(valid_token)

    @pytest.mark.asyncio
    async def test_attachments_decoded(self, settings, valid_token):
        import base64

        raw = b"hello world"
        http = AsyncMock(spec=httpx.AsyncClient)
        http.get = AsyncMock(
            return_value=_resp(
                200,
                {
                    "value": [
                        {
                            "@odata.type": "#microsoft.graph.fileAttachment",
                            "id": "att1",
                            "name": "notes.txt",
                            "contentType": "text/plain",
                            "size": len(raw),
                            "contentBytes": base64.b64encode(raw).decode(),
                        }
                    ]
                },
            )
        )
        svc = MicrosoftGraphService(settings=settings, http_client=http)
        atts = await svc.get_message_attachments(valid_token, "msg1")
        assert atts[0]["name"] == "notes.txt"
        assert atts[0]["content_bytes"] == raw


class TestOutlookMailFiltering:
    @pytest.mark.asyncio
    async def test_keyword_filter_and_rag_document(self, settings, valid_token):
        # Auth service stub that returns our token without DB.
        auth = MagicMock()
        auth.load_token = AsyncMock(return_value=valid_token)

        graph = MicrosoftGraphService(settings=settings)
        graph.get_messages = AsyncMock(
            return_value=[
                {
                    "id": "m1",
                    "subject": "ALPHA POC kickoff",
                    "from": {"emailAddress": {"address": "boss@c.com"}},
                    "toRecipients": [{"emailAddress": {"address": "me@c.com"}}],
                    "receivedDateTime": "2026-08-31T09:00:00Z",
                    "bodyPreview": "let's start the POC",
                    "body": {"contentType": "text", "content": "POC details here"},
                    "webLink": "https://outlook/m1",
                    "hasAttachments": False,
                },
                {
                    "id": "m2",
                    "subject": "Lunch",
                    "from": {"emailAddress": {"address": "friend@c.com"}},
                    "toRecipients": [],
                    "receivedDateTime": "2026-08-31T12:00:00Z",
                    "bodyPreview": "food",
                    "body": {"contentType": "text", "content": "no keywords"},
                    "webLink": "https://outlook/m2",
                    "hasAttachments": False,
                },
            ]
        )
        auth.graph = graph

        svc = OutlookMailService(settings=settings, auth=auth, graph=graph)
        emails = await svc.fetch_emails(
            user_id=uuid.uuid4(),
            project="ALPHA",
            keywords=["POC"],
            include_attachments=False,
        )

        assert len(emails) == 1
        assert emails[0].id == "m1"
        assert "ALPHA" in emails[0].matched_keywords or "POC" in emails[0].matched_keywords
        doc = emails[0].to_rag_document()
        assert doc["source"] == "outlook_email"
        assert doc["project"] == "ALPHA"
        assert doc["text"]
