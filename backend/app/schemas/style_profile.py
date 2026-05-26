"""Style profile API schemas."""

import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, computed_field


class StyleProfileCreateRequest(BaseModel):
    """Request used to generate an account style profile."""

    video_asset_ids: list[str] = Field(
        description="Historical published video asset IDs to include in the profile.",
        min_length=1,
    )


class StyleProfileResponse(BaseModel):
    """Style profile response returned by profile APIs."""

    id: str = Field(description="Unique style profile ID.")
    source_video_ids_json: str = Field(description="JSON array of source video asset IDs.")
    profile_json_path: str = Field(description="Path to the generated profile JSON artifact.")
    created_at: datetime = Field(description="Time when the profile was created.")

    @computed_field
    @property
    def generated_by(self) -> str:
        """Return the profile generation source from the artifact JSON."""
        try:
            artifact = json.loads(Path(self.profile_json_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return "unknown"
        value = artifact.get("generated_by", "rule_based")
        return value if isinstance(value, str) else "unknown"

    model_config = {"from_attributes": True}


class StyleProfileArtifact(BaseModel):
    """Account-level style profile artifact for downstream edit planning."""

    source_video_ids: list[str] = Field(description="Source historical video asset IDs.")
    source_analysis_ids: list[str] = Field(description="Video analysis IDs used by the profile.")
    video_count: int = Field(description="Number of analyzed videos included.")
    average_duration_seconds: float | None = Field(description="Average source video duration.")
    common_aspect_ratio: str | None = Field(description="Most common detected aspect ratio.")
    average_frame_rate: float | None = Field(description="Average detected frame rate.")
    audio_presence_rate: float = Field(description="Share of source videos with audio.")
    average_keyframe_count: float = Field(description="Average extracted keyframe count.")
    editing_notes: list[str] = Field(description="Deterministic MVP observations.")
    created_at: datetime = Field(description="Artifact creation time.")
