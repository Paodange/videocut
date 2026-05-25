"""Database session management."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def create_database() -> None:
    """Create database tables for all imported ORM models."""
    from app.models import (  # noqa: F401
        clip_segment,
        edit_version,
        optimization_report,
        performance_record,
        style_profile,
        video_analysis,
        video_asset,
    )

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session]:
    """Yield a database session for FastAPI dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
