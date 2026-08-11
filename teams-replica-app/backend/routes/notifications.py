"""Notification routes - POST/GET /api/notifications."""
import os
import sys
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from database.connection import get_db
from services.notification_service import NotificationService
from backend.schemas import NotificationCreate, NotificationResponse
from backend.auth_utils import get_current_user_id

router = APIRouter()


@router.post("/notifications", response_model=NotificationResponse)
async def create_notification(
    notification: NotificationCreate,
    db: Session = Depends(get_db),
):
    """Create a new notification."""
    service = NotificationService(db)
    notif = service.create_notification(
        user_id=notification.user_id,
        title=notification.title,
        body=notification.body,
        notification_type=notification.notification_type,
        source=notification.source,
        reference_id=notification.reference_id,
    )
    return notif


@router.get("/notifications", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = False,
    limit: int = 50,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get notifications for the current user."""
    service = NotificationService(db)
    return service.get_notifications(
        user_id=user_id,
        unread_only=unread_only,
        limit=limit,
    )


@router.get("/notifications/count")
async def get_notification_count(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get unread notification count."""
    service = NotificationService(db)
    count = service.get_unread_count(user_id)
    return {"unread_count": count}


@router.put("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Mark a notification as read."""
    service = NotificationService(db)
    success = service.mark_as_read(notification_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"status": "read"}


@router.put("/notifications/read-all")
async def mark_all_read(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Mark all notifications as read."""
    service = NotificationService(db)
    count = service.mark_all_as_read(user_id)
    return {"marked_read": count}
