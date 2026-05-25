"""Shared test fixtures for backend API tests."""

from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.storage import StorageManager
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def isolated_app(tmp_path: Path) -> Generator[None]:
    """Configure the FastAPI app with isolated database and storage for a test.

    Args:
        tmp_path: Pytest temporary directory fixture.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session]:
        """Yield an isolated in-memory database session for a test."""
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    original_storage_root = settings.storage_root
    settings.storage_root = tmp_path / "storage"
    StorageManager(settings.storage_root).ensure_layout()
    app.dependency_overrides[get_db] = override_get_db

    try:
        yield
    finally:
        app.dependency_overrides.clear()
        settings.storage_root = original_storage_root

