"""SQLAlchemy declarative base for ORM model definitions."""

import uuid

from sqlalchemy import String, TypeDecorator
from sqlalchemy.orm import DeclarativeBase


class GUID(TypeDecorator):
    """Platform-independent UUID type.

    Uses String(36) for SQLite compatibility instead of PostgreSQL's native UUID.
    Stores UUIDs as their string representation and converts back to uuid.UUID on load.
    """

    impl = String(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if isinstance(value, uuid.UUID):
                return str(value)
            return str(uuid.UUID(value))
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return uuid.UUID(value)
        return value


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""

    pass
