"""Optimization report database model."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OptimizationReport(Base):
    """Data-backed recommendations generated from performance records."""

    __tablename__ = "optimization_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    style_profile_id: Mapped[str] = mapped_column(ForeignKey("style_profiles.id"), index=True)
    performance_record_ids_json: Mapped[str] = mapped_column(Text)
    recommendations_json_path: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )

