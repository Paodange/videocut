"""Video analysis database model."""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VideoAnalysisStatus(StrEnum):
    """Lifecycle status for a video analysis job."""

    COMPLETED = "completed"
    FAILED = "failed"


class VideoAnalysis(Base):
    """Structured analysis artifact generated from an uploaded video asset."""

    __tablename__ = "video_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    video_asset_id: Mapped[str] = mapped_column(ForeignKey("video_assets.id"), index=True)
    status: Mapped[VideoAnalysisStatus] = mapped_column(Enum(VideoAnalysisStatus), index=True)
    analysis_json_path: Mapped[str] = mapped_column(Text)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    keyframes_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

