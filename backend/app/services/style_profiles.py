"""Style profile generation services."""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.models.style_profile import StyleProfile
from app.models.video_analysis import VideoAnalysis, VideoAnalysisStatus
from app.schemas.style_profile import StyleProfileArtifact
from app.services.llm.client import LlmError, OpenAICompatibleJsonClient
from app.services.llm.prompts import STYLE_PROFILE_SYSTEM_PROMPT, build_style_profile_prompt
from app.services.llm.schemas import LlmStyleProfile


class StyleProfileError(RuntimeError):
    """Raised when a style profile cannot be generated."""


class StyleProfileService:
    """Generate account-level style profiles from completed video analyses."""

    def __init__(
        self,
        db: Session,
        storage_manager: StorageManager,
        llm_client: OpenAICompatibleJsonClient | None = None,
    ) -> None:
        """Create a style profile service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build artifact paths.
            llm_client: Optional OpenAI-compatible JSON client.
        """
        self.db = db
        self.storage_manager = storage_manager
        self.llm_client = llm_client or OpenAICompatibleJsonClient()

    def create_profile(self, video_asset_ids: list[str]) -> StyleProfile:
        """Generate and persist a style profile from historical video assets.

        Args:
            video_asset_ids: Historical video asset IDs that should contribute to the profile.

        Raises:
            StyleProfileError: Raised when no completed analysis exists for an input video.
        """
        analyses = [self._get_latest_completed_analysis(asset_id) for asset_id in video_asset_ids]
        artifacts = [self._read_json(Path(analysis.analysis_json_path)) for analysis in analyses]
        profile_id = self._build_profile_id()
        profile_path = self.storage_manager.analysis_dir / f"{profile_id}.style_profile.json"
        artifact = self._build_llm_profile_payload(video_asset_ids, analyses, artifacts)
        if artifact is None:
            fallback_artifact = self._build_profile_artifact(video_asset_ids, analyses, artifacts)
            artifact = fallback_artifact.model_dump(mode="json")
        self._write_json(profile_path, artifact)

        profile = StyleProfile(
            id=profile_id,
            source_video_ids_json=json.dumps(video_asset_ids, ensure_ascii=False),
            profile_json_path=str(profile_path),
        )
        self.db.add(profile)
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def list_profiles(self) -> list[StyleProfile]:
        """Return generated style profiles ordered by creation time."""
        statement = select(StyleProfile).order_by(StyleProfile.created_at.desc())
        return list(self.db.scalars(statement).all())

    def get_profile(self, profile_id: str) -> StyleProfile | None:
        """Return a single style profile by ID.

        Args:
            profile_id: Unique style profile ID.
        """
        return self.db.get(StyleProfile, profile_id)

    def _build_llm_profile_payload(
        self,
        video_asset_ids: list[str],
        analyses: list[VideoAnalysis],
        artifacts: list[dict],
    ) -> dict | None:
        """Build an LLM-generated style profile payload when enabled.

        Returns:
            LLM style profile payload, or None when disabled or failed.
        """
        if not settings.llm_enabled:
            return None
        try:
            enriched_artifacts = [
                self._enrich_artifact_with_optional_files(artifact)
                for artifact in artifacts
            ]
            prompt = build_style_profile_prompt(video_asset_ids, enriched_artifacts)
            response = self.llm_client.generate_json(STYLE_PROFILE_SYSTEM_PROMPT, prompt)
            profile = LlmStyleProfile.model_validate(response)
            return {
                "source_video_ids": video_asset_ids,
                "source_analysis_ids": [analysis.id for analysis in analyses],
                "video_count": len(artifacts),
                "generated_by": "llm",
                "llm_profile": profile.model_dump(mode="json"),
                "created_at": datetime.now(UTC).isoformat(),
            }
        except (LlmError, ValueError, OSError) as exc:
            self._write_llm_fallback_log(video_asset_ids, str(exc))
            return None

    def _get_latest_completed_analysis(self, video_asset_id: str) -> VideoAnalysis:
        """Return the latest completed analysis for a video asset."""
        statement = (
            select(VideoAnalysis)
            .where(VideoAnalysis.video_asset_id == video_asset_id)
            .where(VideoAnalysis.status == VideoAnalysisStatus.COMPLETED)
            .order_by(VideoAnalysis.created_at.desc())
            .limit(1)
        )
        analysis = self.db.scalars(statement).first()
        if analysis is None:
            raise StyleProfileError(
                f"No completed analysis found for video asset '{video_asset_id}'."
            )
        return analysis

    def _build_profile_artifact(
        self,
        video_asset_ids: list[str],
        analyses: list[VideoAnalysis],
        artifacts: list[dict],
    ) -> StyleProfileArtifact:
        """Aggregate completed video analysis artifacts into a style profile."""
        durations = self._number_values(artifacts, "duration_seconds")
        frame_rates = self._number_values(artifacts, "frame_rate")
        aspect_ratios = [
            self._aspect_ratio(artifact.get("width"), artifact.get("height"))
            for artifact in artifacts
            if artifact.get("width") and artifact.get("height")
        ]
        keyframe_counts = [len(artifact.get("keyframes", [])) for artifact in artifacts]
        has_audio_count = sum(1 for artifact in artifacts if artifact.get("has_audio"))
        video_count = len(artifacts)
        common_aspect_ratio = (
            Counter(aspect_ratios).most_common(1)[0][0] if aspect_ratios else None
        )

        return StyleProfileArtifact(
            source_video_ids=video_asset_ids,
            source_analysis_ids=[analysis.id for analysis in analyses],
            video_count=video_count,
            average_duration_seconds=self._average(durations),
            common_aspect_ratio=common_aspect_ratio,
            average_frame_rate=self._average(frame_rates),
            audio_presence_rate=has_audio_count / video_count if video_count else 0,
            average_keyframe_count=self._average(keyframe_counts) or 0,
            editing_notes=self._build_notes(durations, common_aspect_ratio, keyframe_counts),
            created_at=datetime.now(UTC),
        )

    def _build_notes(
        self,
        durations: list[float],
        common_aspect_ratio: str | None,
        keyframe_counts: list[int],
    ) -> list[str]:
        """Build deterministic MVP observations from aggregate metrics."""
        notes: list[str] = []
        average_duration = self._average(durations)
        average_keyframes = self._average(keyframe_counts)
        if average_duration is not None:
            notes.append(f"Historical average duration is {average_duration:.1f} seconds.")
        if common_aspect_ratio is not None:
            notes.append(f"Most common aspect ratio is {common_aspect_ratio}.")
        if average_keyframes is not None:
            notes.append(f"Average sampled keyframe count is {average_keyframes:.1f}.")
        if not notes:
            notes.append("Not enough analysis data to infer style signals yet.")
        return notes

    def _enrich_artifact_with_optional_files(self, artifact: dict) -> dict:
        """Add compact transcript and scene summaries to an analysis artifact."""
        enriched = dict(artifact)
        transcript_path = artifact.get("transcript_json_path")
        if transcript_path:
            enriched["transcript_text"] = self._read_transcript_text(Path(transcript_path))
        scene_path = artifact.get("scene_detection_json_path")
        if scene_path:
            enriched["scene_detection_summary"] = self._read_scene_summary(Path(scene_path))
        return enriched

    def _read_transcript_text(self, transcript_path: Path, max_chars: int = 4000) -> str:
        """Read compact transcript text from a transcript JSON artifact.

        Args:
            transcript_path: Transcript JSON path.
            max_chars: Maximum characters included in the LLM prompt.
        """
        if not transcript_path.exists():
            return ""
        payload = self._read_json(transcript_path)
        text = " ".join(
            str(segment.get("text", "")).strip()
            for segment in payload.get("segments", [])
            if segment.get("text")
        )
        return text[:max_chars]

    def _read_scene_summary(self, scene_path: Path) -> dict:
        """Read compact scene detection summary from a scene JSON artifact."""
        if not scene_path.exists():
            return {}
        payload = self._read_json(scene_path)
        scenes = payload.get("scenes", [])
        durations = [
            float(scene["duration_seconds"])
            for scene in scenes
            if scene.get("duration_seconds") is not None
        ]
        return {
            "scene_count": payload.get("scene_count", len(scenes)),
            "average_scene_duration": self._average(durations),
        }

    def _write_llm_fallback_log(self, video_asset_ids: list[str], error_message: str) -> None:
        """Write a diagnostic log when LLM style profiling falls back to rules."""
        log_dir = self.storage_manager.analysis_dir / "llm_runs"
        log_path = log_dir / f"style-profile-fallback-{self._build_profile_id()}.json"
        payload = {
            "source_video_ids": video_asset_ids,
            "error": error_message,
            "fallback": "rule_based_style_profile",
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(log_path, payload)

    def _number_values(self, artifacts: list[dict], key: str) -> list[float]:
        """Collect numeric values from artifact dictionaries."""
        return [
            float(artifact[key])
            for artifact in artifacts
            if artifact.get(key) is not None
        ]

    def _average(self, values: list[float] | list[int]) -> float | None:
        """Return the average value or None for an empty list."""
        if not values:
            return None
        return sum(values) / len(values)

    def _aspect_ratio(self, width: int, height: int) -> str:
        """Return a reduced width:height aspect ratio string."""
        divisor = self._greatest_common_divisor(width, height)
        return f"{width // divisor}:{height // divisor}"

    def _greatest_common_divisor(self, left: int, right: int) -> int:
        """Return the greatest common divisor for two positive integers."""
        while right:
            left, right = right, left % right
        return left

    def _build_profile_id(self) -> str:
        """Build a readable profile ID for generated artifacts."""
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        return f"style-profile-{timestamp}"

    def _read_json(self, path: Path) -> dict:
        """Read a JSON artifact from disk."""
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(self, path: Path, payload: dict) -> None:
        """Write a JSON artifact with UTF-8 encoding."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
