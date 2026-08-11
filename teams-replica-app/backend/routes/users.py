"""User routes - GET /api/users."""
import os
import sys
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.user_service import UserService
from backend.schemas import UserResponse, UserStatusUpdate
from backend.auth_utils import get_current_user_id

router = APIRouter()


@router.get("/users", response_model=List[UserResponse])
async def get_users(
    include_bots: bool = False,
    db: Session = Depends(get_db),
):
    """Get all users."""
    user_service = UserService(db)
    users = user_service.get_all_users(include_bots=include_bots)
    return users


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific user by ID."""
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/users/status")
async def update_status(
    status_update: UserStatusUpdate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update current user's status."""
    user_service = UserService(db)
    user = user_service.update_status(user_id, status_update.status)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"status": user.status}


@router.get("/users/search/{query}")
async def search_users(
    query: str,
    db: Session = Depends(get_db),
):
    """Search users by name or email."""
    user_service = UserService(db)
    users = user_service.search_users(query)
    return [
        {
            "id": u.id,
            "email": u.email,
            "display_name": u.display_name,
            "status": u.status,
        }
        for u in users
    ]
