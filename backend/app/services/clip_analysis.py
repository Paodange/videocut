"""Raw footage clip analysis services."""

import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import StorageManager
from app.models.clip_segment import ClipSegment
from app.models.video_asset import VideoAsset, VideoAssetType
from app.services.video_analysis import FFmpegMediaInspector, VideoAnalysisError


class ClipAnalysisError(RuntimeError):
    """Raised when raw footage cannot be analyzed into clip segments."""


class RawClipAnalysisService:
    """Analyze raw creator footage into a structured clip inventory."""

    def __init__(
        self,
        db: Session,
        storage_manager: StorageManager,
        inspector: FFmpegMediaInspector | None = None,
        segment_seconds: int = 8,
    ) -> None:
        """Create a raw clip analysis service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build artifact paths.
            inspector: Optional media metadata reader.
            segment_seconds: Target segment duration for the MVP fixed-window splitter.
        """
        self.db = db
        self.storage_manager = storage_manager
        self.inspector = inspector or FFmpegMediaInspector()
        self.segment_seconds = segment_seconds

    def analyze(self, video_asset_id: str) -> tuple[Path, list[ClipSegment]]:
        """Analyze a raw video asset into clip segments.

        Args:
            video_asset_id: Uploaded raw footage asset ID.

        Raises:
            ClipAnalysisError: Raised when the asset is missing, not raw, or metadata fails.
        """
        asset = self.db.get(VideoAsset, video_asset_id)
        if asset is None:
            raise ClipAnalysisError("Video asset not found.")
        if asset.type != VideoAssetType.RAW:
            raise ClipAnalysisError("Only raw video assets can use this analyzer.")

        try:
            probe_data = self.inspector.probe(Path(asset.file_path))
        except VideoAnalysisError as exc:
            raise ClipAnalysisError(str(exc)) from exc

        duration = self._duration_from_probe(probe_data)
        if duration is None or duration <= 0:
            raise ClipAnalysisError("Could not determine raw footage duration.")

        segments = self._create_segments(asset.id, duration)
        for segment in segments:
            self.db.add(segment)
        self.db.commit()
        for segment in segments:
            self.db.refresh(segment)

        inventory_path = self.storage_manager.analysis_dir / f"clip-inventory-{asset.id}.json"
        self._write_inventory(inventory_path, asset.id, segments)
        return inventory_path, segments

    def list_segments(self, video_asset_id: str | None = None) -> list[ClipSegment]:
        """Return clip segments, optionally filtered by raw video asset ID.

        Args:
            video_asset_id: Optional raw video asset ID filter.
        """
        statement = select(ClipSegment).order_by(ClipSegment.created_at.desc())
        if video_asset_id is not None:
            statement = statement.where(ClipSegment.video_asset_id == video_asset_id)
        return list(self.db.scalars(statement).all())

    def _create_segments(self, video_asset_id: str, duration: float) -> list[ClipSegment]:
        """Create fixed-window clip segment records for a raw video duration."""
        segments: list[ClipSegment] = []
        start = 0.0
        index = 0
        while start < duration:
            end = min(start + self.segment_seconds, duration)
            segments.append(
                ClipSegment(
                    video_asset_id=video_asset_id,
                    start_time=round(start, 3),
                    end_time=round(end, 3),
                    transcript="",
                    scores_json=json.dumps(self._score_segment(index), ensure_ascii=False),
                    tags_json=json.dumps(self._tags_for_segment(index), ensure_ascii=False),
                    recommended_usage=self._recommended_usage(index),
                )
            )
            start = end
            index += 1
        return segments

    def _score_segment(self, index: int) -> dict[str, float]:
        """Return placeholder MVP scores for a segment index."""
        hook_score = 0.75 if index == 0 else 0.45
        return {
            "clarity_score": 0.5,
            "speaker_energy_score": 0.5,
            "topic_relevance_score": 0.5,
            "hook_potential_score": hook_score,
        }

    def _tags_for_segment(self, index: int) -> list[str]:
        """Return deterministic MVP tags for a segment index."""
        if index == 0:
            return ["candidate_hook", "raw_segment"]
        return ["raw_segment"]

    def _recommended_usage(self, index: int) -> str:
        """Return a simple recommended usage label for a segment index."""
        if index == 0:
            return "opening_candidate"
        return "body_candidate"

    def _duration_from_probe(self, probe_data: dict) -> float | None:
        """Extract duration seconds from ffprobe metadata."""
        duration = probe_data.get("format", {}).get("duration")
        if duration is None:
            video_stream = next(
                (
                    stream
                    for stream in probe_data.get("streams", [])
                    if stream.get("codec_type") == "video"
                ),
                {},
            )
            duration = video_stream.get("duration")
        return float(duration) if duration is not None else None

    def _write_inventory(
        self,
        path: Path,
        video_asset_id: str,
        segments: list[ClipSegment],
    ) -> None:
        """Write a clip inventory JSON artifact for review and downstream planning."""
        payload = {
            "video_asset_id": video_asset_id,
            "segment_count": len(segments),
            "segments": [
                {
                    "id": segment.id,
                    "start_time": segment.start_time,
                    "end_time": segment.end_time,
                    "transcript": segment.transcript,
                    "scores": json.loads(segment.scores_json),
                    "tags": json.loads(segment.tags_json),
                    "recommended_usage": segment.recommended_usage,
                }
                for segment in segments
            ],
            "created_at": datetime.now(UTC).isoformat(),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
