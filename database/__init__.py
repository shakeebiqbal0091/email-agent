"""
Database session management.

Usage:
    from database import get_db

    with get_db() as db:
        db.add(some_model)
        db.commit()
"""

import os
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from database.models import Base
from loguru import logger

_engine = None
_SessionLocal = None


def _get_engine():
    global _engine
    if _engine is None:
        database_url = os.getenv("DATABASE_URL")
        if not database_url:
            raise RuntimeError("DATABASE_URL environment variable not set")
        _engine = create_engine(database_url, pool_pre_ping=True)
    return _engine


def _get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=_get_engine(), expire_on_commit=False)
    return _SessionLocal


def init_db():
    """Create all tables if they don't exist (used in development/testing)."""
    Base.metadata.create_all(bind=_get_engine())
    logger.info("Database tables initialized")


@contextmanager
def get_db() -> Session:
    """Context manager for database sessions. Auto-rollbacks on exceptions."""
    SessionLocal = _get_session_factory()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
