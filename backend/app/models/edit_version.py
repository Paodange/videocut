"""Edit version database model."""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EditVersionStatus(StrEnum):
    """Lifecycle status for an edit version."""

    PLANNED = "planned"
    RENDERED = "rendered"
    FAILED = "failed"


class EditVersion(Base):
    """Candidate video edit plan generated from a style profile and raw clips."""

    __tablename__ = "edit_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    style_profile_id: Mapped[str] = mapped_column(ForeignKey("style_profiles.id"), index=True)
    source_clip_ids_json: Mapped[str] = mapped_column(Text)
    edit_plan_json_path: Mapped[str] = mapped_column(Text)
    output_file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[EditVersionStatus] = mapped_column(
        Enum(EditVersionStatus),
        default=EditVersionStatus.PLANNED,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

