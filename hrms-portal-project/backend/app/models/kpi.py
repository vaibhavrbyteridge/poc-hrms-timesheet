"""KPI (Key Performance Indicator) SQLAlchemy models.

Supports quarterly KPI management:
- KPIQuarter: Defines a quarter with its KPIs and mandatory count
- KPIDefinition: Individual KPI tasks defined by managers
- KPICompletion: Employee completion records for each KPI
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.base import Base, GUID


class KPIQuarter(Base):
    """Represents a quarter period for KPI tracking.
    
    A quarter contains multiple KPIs and specifies how many are mandatory.
    """

    __tablename__ = "kpi_quarters"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)  # e.g., "Q3 2026"
    year = Column(Integer, nullable=False)
    quarter = Column(Integer, nullable=False)  # 1, 2, 3, or 4
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    mandatory_count = Column(Integer, default=0, nullable=False)  # How many KPIs are mandatory
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(GUID(), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    kpis = relationship("KPIDefinition", back_populates="quarter", cascade="all, delete-orphan")
    creator = relationship("User", foreign_keys=[created_by])


class KPIDefinition(Base):
    """Individual KPI task defined by a manager.
    
    Each KPI belongs to a quarter and can be marked as mandatory.
    """

    __tablename__ = "kpi_definitions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    quarter_id = Column(GUID(), ForeignKey("kpi_quarters.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_mandatory = Column(Boolean, default=False, nullable=False)
    order_index = Column(Integer, default=0, nullable=False)  # For ordering KPIs
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    quarter = relationship("KPIQuarter", back_populates="kpis")
    completions = relationship("KPICompletion", back_populates="kpi", cascade="all, delete-orphan")


class KPICompletion(Base):
    """Employee's completion record for a specific KPI.
    
    Tracks whether an employee has completed a KPI and their notes.
    """

    __tablename__ = "kpi_completions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    kpi_id = Column(GUID(), ForeignKey("kpi_definitions.id"), nullable=False, index=True)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=False, index=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    completion_note = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    kpi = relationship("KPIDefinition", back_populates="completions")
    user = relationship("User")
