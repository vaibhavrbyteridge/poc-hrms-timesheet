"""Audit log filter and response schemas."""

from datetime import date
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AuditFilter(BaseModel):
    """Schema for filtering audit log entries."""

    start_date: Optional[date] = None
    end_date: Optional[date] = None
    user_id: Optional[UUID] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(100, ge=1, le=100)
