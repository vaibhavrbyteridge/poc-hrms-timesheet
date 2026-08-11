"""Authentication routes."""
import os
import sys
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.user_service import UserService
from backend.schemas import LoginRequest, RegisterRequest, TokenResponse
from backend.auth_utils import create_access_token, get_current_user_id

router = APIRouter()


@router.post("/register")
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user."""
    user_service = UserService(db)
    existing = user_service.get_user_by_email(request.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = user_service.create_user(
        email=request.email,
        password=request.password,
        display_name=request.display_name,
    )

    token = create_access_token(
        data={"sub": user.id, "email": user.email, "name": user.display_name, "role": user.role}
    )

    return TokenResponse(
        access_token=token,
        expires_in=3600,
        refresh_token=f"refresh_{token[:20]}",
        user={
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "status": user.status,
            "role": user.role,
            "avatar_url": user.avatar_url,
        },
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate user and return JWT token."""
    user_service = UserService(db)
    user = user_service.authenticate(request.email, request.password)

    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(
        data={"sub": user.id, "email": user.email, "name": user.display_name, "role": user.role}
    )

    return TokenResponse(
        access_token=token,
        expires_in=3600,
        refresh_token=f"refresh_{token[:20]}",
        user={
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "status": user.status,
            "role": user.role,
            "avatar_url": user.avatar_url,
        },
    )


@router.get("/me")
async def get_current_user(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get current authenticated user profile."""
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "status": user.status,
        "role": user.role,
        "job_title": user.job_title,
        "department": user.department,
        "avatar_url": user.avatar_url,
    }
