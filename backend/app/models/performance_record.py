"""Platform performance record database model."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PerformanceRecord(Base):
    """Performance metrics imported for a published edit version."""

    __tablename__ = "performance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    edit_version_id: Mapped[str] = mapped_column(ForeignKey("edit_versions.id"), index=True)
    platform: Mapped[str] = mapped_column(String(50), default="douyin", index=True)
    platform_video_id: Mapped[str] = mapped_column(String(100), index=True)
    publish_time: Mapped[str] = mapped_column(String(50))
    views: Mapped[int] = mapped_column(Integer)
    likes: Mapped[int] = mapped_column(Integer)
    comments: Mapped[int] = mapped_column(Integer)
    shares: Mapped[int] = mapped_column(Integer)
    avg_watch_duration: Mapped[float] = mapped_column(Float)
    completion_rate: Mapped[float] = mapped_column(Float)
    raw_data_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

