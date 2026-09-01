"""Timesheet entry request/response schemas."""

import re
from datetime import date, timedelta
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TimesheetCreate(BaseModel):
    """Schema for creating a new timesheet entry."""

    entry_date: date
    # jira_ref is optional: work without a Jira ticket (standups, KPI, manual
    # docs, meetings) is logged with jira_ref=None. When provided it must match
    # the Jira pattern.
    jira_ref: Optional[str] = Field(default=None, max_length=16)
    description: str = Field(min_length=1, max_length=500)
    hours: float = Field(ge=0.25, le=24.00)
    source: Literal["jira", "kpi_kra", "user_input", "teams_call", "calendar"]

    @field_validator("jira_ref")
    @classmethod
    def validate_jira_ref(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if not re.match(r"^[A-Z]{2,10}-\d{1,5}$", v):
            raise ValueError(
                "Jira reference must be 2-10 uppercase letters, hyphen, 1-5 digits"
            )
        return v

    @field_validator("hours")
    @classmethod
    def validate_hours_precision(cls, v: float) -> float:
        if round(v, 2) != v:
            raise ValueError("Hours must have at most 2 decimal places")
        return v

    @field_validator("entry_date")
    @classmethod
    def validate_entry_date(cls, v: date) -> date:
        today = date.today()
        if v > today:
            raise ValueError("Entry date cannot be in the future")
        # Allow entries from the start of the current year or 365 days back
        year_start = date(today.year, 1, 1)
        days_ago = today - timedelta(days=365)
        min_date = min(year_start, days_ago)
        if v < min_date:
            raise ValueError("Entry date cannot be more than 1 year in the past")
        return v


class TimesheetUpdate(BaseModel):
    """Schema for updating an existing timesheet entry (partial update)."""

    entry_date: Optional[date] = None
    jira_ref: Optional[str] = Field(None, max_length=16)
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    hours: Optional[float] = Field(None, ge=0.25, le=24.00)
    status: Optional[Literal["draft", "submitted"]] = None

    @field_validator("jira_ref")
    @classmethod
    def validate_jira_ref(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(r"^[A-Z]{2,10}-\d{1,5}$", v):
            raise ValueError(
                "Jira reference must be 2-10 uppercase letters, hyphen, 1-5 digits"
            )
        return v

    @field_validator("hours")
    @classmethod
    def validate_hours_precision(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and round(v, 2) != v:
            raise ValueError("Hours must have at most 2 decimal places")
        return v

    @field_validator("entry_date")
    @classmethod
    def validate_entry_date(cls, v: Optional[date]) -> Optional[date]:
        if v is not None:
            today = date.today()
            if v > today:
                raise ValueError("Entry date cannot be in the future")
            # Allow entries from the start of the current year or 365 days back
            year_start = date(today.year, 1, 1)
            days_ago = today - timedelta(days=365)
            min_date = min(year_start, days_ago)
            if v < min_date:
                raise ValueError(
                    "Entry date cannot be more than 1 year in the past"
                )
        return v


class TimesheetFilter(BaseModel):
    """Schema for filtering/querying timesheet entries."""

    start_date: Optional[date] = None
    end_date: Optional[date] = None
    search: Optional[str] = Field(None, max_length=100)
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=50)

    @field_validator("end_date")
    @classmethod
    def validate_date_range(cls, v: Optional[date], info) -> Optional[date]:
        start = info.data.get("start_date")
        if v and start and v < start:
            raise ValueError("End date must be after start date")
        if v and start and (v - start).days > 365:
            raise ValueError("Date range cannot exceed 365 days")
        return v


class TimesheetResponse(BaseModel):
    """Schema for a timesheet entry in responses."""

    id: UUID
    user_id: UUID
    entry_date: date
    jira_ref: Optional[str] = None
    description: str
    hours: float
    status: str
    source: str
    created_at: str
    updated_at: Optional[str] = None

    model_config = {"from_attributes": True}
