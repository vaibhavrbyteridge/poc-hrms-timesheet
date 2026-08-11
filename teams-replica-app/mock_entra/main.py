"""
Mock Entra ID (Azure AD) Service.
Simulates OAuth2 authorization, token issuance, and user info endpoints.
"""
import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from jose import jwt
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

app = FastAPI(
    title="Mock Entra ID Service",
    description="Simulates Microsoft Entra ID (Azure AD) OAuth2 endpoints",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JWT_SECRET = os.getenv("JWT_SECRET", "local-dev-secret-key")
JWT_ALGORITHM = "HS256"

# In-memory store for authorization codes
_auth_codes: dict = {}

# Mock user database
MOCK_USERS = {
    "vaibhavr@byteridge.com": {
        "id": "user-001",
        "email": "vaibhavr@byteridge.com",
        "name": "Vaibhav Satish Rokde",
        "preferred_username": "vaibhavr@byteridge.com",
        "roles": ["admin", "user"],
        "job_title": "Software Engineer",
        "department": "Engineering",
        "password": "password123",
    },
    "bob@contoso.com": {
        "id": "user-002",
        "email": "bob@contoso.com",
        "name": "Bob Smith",
        "preferred_username": "bob@contoso.com",
        "roles": ["user"],
        "job_title": "Senior Developer",
        "department": "Engineering",
        "password": "password123",
    },
    "carol@contoso.com": {
        "id": "user-003",
        "email": "carol@contoso.com",
        "name": "Carol Williams",
        "preferred_username": "carol@contoso.com",
        "roles": ["user"],
        "job_title": "Product Manager",
        "department": "Product",
        "password": "password123",
    },
}


class TokenRequest(BaseModel):
    grant_type: str
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    code: Optional[str] = None
    redirect_uri: Optional[str] = None
    refresh_token: Optional[str] = None


class TokenValidateRequest(BaseModel):
    token: str


def _create_token(user_data: dict, expires_minutes: int = 60) -> str:
    """Create a JWT token for a user."""
    payload = {
        "sub": user_data["id"],
        "email": user_data["email"],
        "name": user_data["name"],
        "preferred_username": user_data["preferred_username"],
        "roles": user_data["roles"],
        "aud": "mock-client-id",
        "iss": "https://login.mock-entra.local",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(minutes=expires_minutes),
        "tid": "mock-tenant-id",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@app.get("/")
async def root():
    return {"service": "Mock Entra ID", "version": "1.0.0", "status": "running"}


@app.get("/oauth2/authorize")
async def authorize(
    client_id: str = Query(...),
    response_type: str = Query(default="code"),
    redirect_uri: str = Query(...),
    scope: str = Query(default="openid profile email"),
    state: Optional[str] = Query(default=None),
    login_hint: Optional[str] = Query(default=None),
):
    """
    OAuth2 Authorization endpoint.
    In a real flow, this would show a login page.
    For the mock, it auto-generates an auth code for the first user.
    """
    # Determine which user to authenticate
    user_email = login_hint or "vaibhavr@byteridge.com"
    user = MOCK_USERS.get(user_email)

    if not user:
        raise HTTPException(status_code=400, detail="Unknown user")

    # Generate authorization code
    auth_code = str(uuid.uuid4())
    _auth_codes[auth_code] = {
        "user": user,
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": scope,
        "created_at": datetime.utcnow(),
    }

    # Return the auth code and redirect URI (frontend handles redirect)
    return {
        "code": auth_code,
        "state": state,
        "redirect_uri": f"{redirect_uri}?code={auth_code}&state={state or ''}",
    }


@app.post("/oauth2/token")
async def token(
    grant_type: str = Form(...),
    client_id: Optional[str] = Form(default=None),
    client_secret: Optional[str] = Form(default=None),
    code: Optional[str] = Form(default=None),
    redirect_uri: Optional[str] = Form(default=None),
    refresh_token: Optional[str] = Form(default=None),
):
    """OAuth2 Token endpoint - exchange code or refresh token for access token."""
    if grant_type == "authorization_code":
        if not code or code not in _auth_codes:
            raise HTTPException(status_code=400, detail="Invalid authorization code")

        auth_data = _auth_codes.pop(code)
        user = auth_data["user"]

        access_token = _create_token(user, expires_minutes=60)
        refresh = str(uuid.uuid4())

        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": 3600,
            "refresh_token": refresh,
            "scope": auth_data["scope"],
            "id_token": _create_token(user, expires_minutes=60),
        }

    elif grant_type == "refresh_token":
        # For mock, just issue a new token for the primary user
        user = MOCK_USERS["vaibhavr@byteridge.com"]
        access_token = _create_token(user, expires_minutes=60)

        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": 3600,
            "refresh_token": str(uuid.uuid4()),
            "scope": "openid profile email",
        }

    elif grant_type == "client_credentials":
        # App-only token
        payload = {
            "sub": client_id or "mock-app",
            "aud": "https://graph.mock.local",
            "iss": "https://login.mock-entra.local",
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=60),
            "roles": ["Application.ReadWrite.All"],
        }
        access_token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": 3600,
        }

    else:
        raise HTTPException(status_code=400, detail=f"Unsupported grant_type: {grant_type}")


@app.get("/userinfo")
async def userinfo(authorization: Optional[str] = Header(None)):
    """OpenID Connect UserInfo endpoint."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")

    token = authorization.replace("Bearer ", "") if authorization.startswith("Bearer ") else authorization

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email = payload.get("email", "")
        user = MOCK_USERS.get(email, {})

        return {
            "sub": payload.get("sub"),
            "name": payload.get("name"),
            "email": email,
            "preferred_username": payload.get("preferred_username"),
            "roles": payload.get("roles", []),
            "job_title": user.get("job_title"),
            "department": user.get("department"),
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


@app.post("/oauth2/validate")
async def validate_token(request: TokenValidateRequest):
    """Validate a token and return its claims."""
    try:
        payload = jwt.decode(request.token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "valid": True,
            "claims": payload,
            "expires_at": payload.get("exp"),
        }
    except Exception as e:
        return {"valid": False, "error": str(e)}


@app.post("/oauth2/logout")
async def logout(token: Optional[str] = None):
    """Invalidate a session (mock - just acknowledges)."""
    return {"status": "logged_out"}


@app.get("/.well-known/openid-configuration")
async def openid_configuration():
    """OpenID Connect discovery document."""
    base_url = "http://localhost:8002"
    return {
        "issuer": "https://login.mock-entra.local",
        "authorization_endpoint": f"{base_url}/oauth2/authorize",
        "token_endpoint": f"{base_url}/oauth2/token",
        "userinfo_endpoint": f"{base_url}/userinfo",
        "jwks_uri": f"{base_url}/.well-known/jwks",
        "response_types_supported": ["code", "token", "id_token"],
        "subject_types_supported": ["pairwise"],
        "id_token_signing_alg_values_supported": ["HS256"],
        "scopes_supported": ["openid", "profile", "email", "offline_access"],
        "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
    }
