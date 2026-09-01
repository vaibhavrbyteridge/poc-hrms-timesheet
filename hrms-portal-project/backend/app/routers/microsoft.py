"""Microsoft (Entra ID + Graph) delegated-OAuth router.

Endpoints (mounted under /api/microsoft to match the app's routing convention):

- GET  /api/microsoft/auth/login    → redirect user to Microsoft sign-in
- GET  /api/microsoft/auth/callback  → OAuth redirect target; exchanges code for token
- GET  /api/microsoft/status         → is the current user connected? which account?
- GET  /api/microsoft/test           → diagnostic: /me, /me/messages, /me/calendarView
- POST /api/microsoft/disconnect      → remove the stored Microsoft token
- GET  /api/microsoft/mail            → fetch + filter emails (+attachments) for RAG later

Auth model:
- The HRMS session (JWT) identifies WHICH HRMS user is connecting. The Microsoft
  token is stored against that HRMS user (users.ms_graph_token_encrypted).
- /auth/login and /auth/callback are public paths (the browser hits them during
  the Microsoft redirect dance). The HRMS user id is carried through the OAuth
  ``state`` parameter, signed as a short-lived JWT so it cannot be forged.
"""

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database.engine import get_db_session
from app.dependencies import get_cached_settings
from app.services.microsoft_auth_service import MicrosoftAuthService
from app.services.microsoft_graph_service import (
    GraphApiError,
    GraphAuthError,
    GraphNotConnectedError,
    MicrosoftGraphService,
)
from app.services.outlook_mail_service import OutlookMailService

logger = logging.getLogger("app.routers.microsoft")

router = APIRouter(prefix="/api/microsoft", tags=["microsoft"])

# The OAuth ``state`` is a short-lived signed token carrying the HRMS user id.
STATE_EXPIRY_MINUTES = 10


def _make_state(settings: Settings, user_id: str) -> str:
    payload = {
        "sub": user_id,
        "purpose": "ms_oauth_state",
        "exp": datetime.now(tz=timezone.utc) + timedelta(minutes=STATE_EXPIRY_MINUTES),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def _read_state(settings: Settings, state: str) -> str:
    try:
        payload = jwt.decode(
            state, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError as exc:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state.") from exc
    if payload.get("purpose") != "ms_oauth_state" or not payload.get("sub"):
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")
    return payload["sub"]


def _require_user(request: Request) -> UUID:
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UUID(user_id)


async def get_ms_auth_service(
    settings: Annotated[Settings, Depends(get_cached_settings)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> MicrosoftAuthService:
    return MicrosoftAuthService(settings=settings, db=db)


# --------------------------------------------------------------------------- #
# OAuth flow
# --------------------------------------------------------------------------- #
@router.get("/auth/login")
async def microsoft_login(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    state_token: Optional[str] = Query(default=None),
):
    """Redirect the user to the Microsoft sign-in page.

    The HRMS user id is taken from the JWT (normal case) or, when the browser
    navigates here directly without an Authorization header, from a
    ``state_token`` query param that the frontend obtained from /status flow.
    """
    user_id = getattr(request.state, "user_id", None)
    if not user_id and state_token:
        user_id = _read_state(settings, state_token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required.")

    graph = MicrosoftGraphService(settings=settings)
    state = _make_state(settings, str(user_id))
    auth_url = graph.build_authorization_url(state=state)
    return RedirectResponse(url=auth_url)


@router.get("/auth/url")
async def microsoft_auth_url(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
):
    """Return the Microsoft sign-in URL as JSON (for frontend fetch + redirect).

    Useful because the frontend can call this with its JWT, then navigate the
    browser to the returned URL.
    """
    user_id = _require_user(request)
    graph = MicrosoftGraphService(settings=settings)
    state = _make_state(settings, str(user_id))
    return {"auth_url": graph.build_authorization_url(state=state)}


@router.get("/auth/callback")
async def microsoft_callback(
    settings: Annotated[Settings, Depends(get_cached_settings)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    error_description: Optional[str] = Query(default=None),
):
    """OAuth redirect target. Exchanges the auth code for a delegated token."""
    if error:
        logger.warning("Microsoft OAuth callback returned error: %s", error)
        raise HTTPException(
            status_code=400,
            detail=f"Microsoft sign-in failed: {error}. {error_description or ''}".strip(),
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth code or state.")

    user_id = _read_state(settings, state)

    graph = MicrosoftGraphService(settings=settings)
    try:
        token = graph.exchange_code_for_token(code)
    except GraphAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    auth = MicrosoftAuthService(settings=settings, db=db, graph=graph)
    await auth.save_token(UUID(user_id), token)
    await db.commit()

    # Send the user back to the frontend, connected.
    redirect = settings.ms_graph_post_login_redirect
    sep = "&" if "?" in redirect else "?"
    return RedirectResponse(url=f"{redirect}{sep}ms_connected=1")


# --------------------------------------------------------------------------- #
# Status / diagnostics
# --------------------------------------------------------------------------- #
@router.get("/status")
async def microsoft_status(
    request: Request,
    auth: Annotated[MicrosoftAuthService, Depends(get_ms_auth_service)],
):
    """Return the current user's Microsoft connection status (non-sensitive)."""
    user_id = _require_user(request)
    return await auth.get_status(user_id)


@router.post("/disconnect")
async def microsoft_disconnect(
    request: Request,
    auth: Annotated[MicrosoftAuthService, Depends(get_ms_auth_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
):
    """Remove the current user's stored Microsoft token."""
    user_id = _require_user(request)
    await auth.disconnect(user_id)
    await db.commit()
    return {"connected": False}


@router.get("/test")
async def microsoft_test(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth: Annotated[MicrosoftAuthService, Depends(get_ms_auth_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
):
    """Diagnostic: verify auth + /me + /me/messages + /me/calendarView.

    Never returns token material.
    """
    user_id = _require_user(request)
    result: dict = {
        "connected": False,
        "user": None,
        "calendar": {"success": False, "count": 0},
        "mail": {"success": False, "count": 0},
    }

    try:
        token = await auth.load_token(user_id)
        await db.commit()
    except GraphNotConnectedError:
        raise HTTPException(status_code=409, detail="Microsoft account not connected.")
    except GraphAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))

    graph = auth.graph
    result["connected"] = True

    # /me
    try:
        me = await graph.get_me(token)
        result["user"] = {
            "display_name": me.get("displayName"),
            "email": me.get("mail") or me.get("userPrincipalName"),
        }
    except GraphAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except GraphApiError as exc:
        result["user"] = {"error": str(exc)}

    today = date.today()

    # /me/calendarView
    try:
        events = await graph.get_calendar_view(token, today, today)
        result["calendar"] = {"success": True, "count": len(events)}
    except GraphApiError as exc:
        result["calendar"] = {"success": False, "error": str(exc)}
    except GraphAuthError as exc:
        result["calendar"] = {"success": False, "error": str(exc)}

    # /me/messages
    try:
        messages = await graph.get_messages(token, today, today, top=5)
        result["mail"] = {"success": True, "count": len(messages)}
    except GraphApiError as exc:
        result["mail"] = {"success": False, "error": str(exc)}
    except GraphAuthError as exc:
        result["mail"] = {"success": False, "error": str(exc)}

    return result


# --------------------------------------------------------------------------- #
# Mail (normalized for later RAG connection)
# --------------------------------------------------------------------------- #
@router.get("/mail")
async def microsoft_mail(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth: Annotated[MicrosoftAuthService, Depends(get_ms_auth_service)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    project: Optional[str] = Query(default=None, description="Project name to scope emails"),
    keyword: Optional[str] = Query(default=None, description="Keyword to match in subject/body"),
    start_date: Optional[str] = Query(default=None, description="YYYY-MM-DD (default today)"),
    end_date: Optional[str] = Query(default=None, description="YYYY-MM-DD (default start_date)"),
    include_attachments: bool = Query(default=True),
):
    """Fetch + filter the signed-in user's Outlook emails and attachments.

    Returns normalized email data ready to hand to an external RAG pipeline.
    Attachment bytes are NOT returned over this JSON endpoint (metadata only);
    the service layer exposes bytes for in-process RAG ingestion.
    """
    user_id = _require_user(request)

    try:
        start = date.fromisoformat(start_date) if start_date else date.today()
        end = date.fromisoformat(end_date) if end_date else start
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid date: {exc}")

    keywords = [keyword] if keyword else None
    mail_service = OutlookMailService(settings=settings, auth=auth)

    try:
        emails = await mail_service.fetch_emails(
            user_id=user_id,
            start=start,
            end=end,
            keywords=keywords,
            project=project,
            include_attachments=include_attachments,
        )
        await db.commit()
    except GraphNotConnectedError:
        raise HTTPException(status_code=409, detail="Microsoft account not connected.")
    except GraphAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except GraphApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return {
        "count": len(emails),
        "project": project,
        "emails": [e.to_dict(include_attachment_bytes=False) for e in emails],
    }
