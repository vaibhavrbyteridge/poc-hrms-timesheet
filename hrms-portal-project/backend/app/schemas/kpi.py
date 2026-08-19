"""KPI request/response schemas."""

from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# ============================================================================
# KPI Quarter Schemas
# ============================================================================

class KPIQuarterCreate(BaseModel):
    """Schema for creating a new KPI quarter."""

    name: str = Field(min_length=1, max_length=100)  # e.g., "Q3 2026"
    year: int = Field(ge=2020, le=2100)
    quarter: int = Field(ge=1, le=4)
    start_date: date
    end_date: date
    mandatory_count: int = Field(ge=0, default=0)

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, v: date, info) -> date:
        start = info.data.get("start_date")
        if start and v < start:
            raise ValueError("End date must be after start date")
        return v


class KPIQuarterUpdate(BaseModel):
    """Schema for updating a KPI quarter."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    mandatory_count: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None


class KPIQuarterResponse(BaseModel):
    """Schema for KPI quarter in responses."""

    id: UUID
    name: str
    year: int
    quarter: int
    start_date: date
    end_date: date
    mandatory_count: int
    is_active: bool
    created_by: UUID
    created_at: datetime
    kpi_count: int = 0
    mandatory_kpi_count: int = 0

    model_config = {"from_attributes": True}


# ============================================================================
# KPI Definition Schemas
# ============================================================================

class KPIDefinitionCreate(BaseModel):
    """Schema for creating a new KPI definition."""

    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    is_mandatory: bool = False
    order_index: int = Field(ge=0, default=0)


class KPIDefinitionUpdate(BaseModel):
    """Schema for updating a KPI definition."""

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    is_mandatory: Optional[bool] = None
    order_index: Optional[int] = Field(None, ge=0)


class KPIDefinitionResponse(BaseModel):
    """Schema for KPI definition in responses."""

    id: UUID
    quarter_id: UUID
    title: str
    description: Optional[str]
    is_mandatory: bool
    order_index: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ============================================================================
# KPI Completion Schemas
# ============================================================================

class KPICompletionCreate(BaseModel):
    """Schema for marking a KPI as complete."""

    completion_note: Optional[str] = Field(None, max_length=1000)


class KPICompletionUpdate(BaseModel):
    """Schema for updating KPI completion."""

    is_completed: bool
    completion_note: Optional[str] = Field(None, max_length=1000)


class KPICompletionResponse(BaseModel):
    """Schema for KPI completion in responses."""

    id: UUID
    kpi_id: UUID
    user_id: UUID
    is_completed: bool
    completion_note: Optional[str]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ============================================================================
# Combined/Extended Schemas
# ============================================================================

class KPIWithCompletionResponse(BaseModel):
    """Schema for KPI with user's completion status."""

    id: UUID
    quarter_id: UUID
    title: str
    description: Optional[str]
    is_mandatory: bool
    order_index: int
    created_at: datetime
    # Completion data (may be None if not started)
    is_completed: bool = False
    completion_note: Optional[str] = None
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class KPIQuarterWithKPIsResponse(BaseModel):
    """Schema for KPI quarter with all its KPIs."""

    id: UUID
    name: str
    year: int
    quarter: int
    start_date: date
    end_date: date
    mandatory_count: int
    is_active: bool
    created_by: UUID
    created_at: datetime
    kpis: List[KPIDefinitionResponse] = []

    model_config = {"from_attributes": True}


class KPIQuarterWithProgressResponse(BaseModel):
    """Schema for KPI quarter with user's progress."""

    id: UUID
    name: str
    year: int
    quarter: int
    start_date: date
    end_date: date
    mandatory_count: int
    is_active: bool
    kpis: List[KPIWithCompletionResponse] = []
    # Progress stats
    total_kpis: int = 0
    completed_kpis: int = 0
    mandatory_completed: int = 0

    model_config = {"from_attributes": True}
