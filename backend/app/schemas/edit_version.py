"""Edit version API schemas."""

import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, computed_field

from app.models.edit_version import EditVersionStatus


class EditPlanCreateRequest(BaseModel):
    """Request used to generate candidate edit plans."""

    style_profile_id: str = Field(description="Style profile ID to guide the edit plans.")
    raw_video_asset_id: str | None = Field(
        default=None,
        description="Single raw video asset ID kept for backward compatibility.",
    )
    raw_video_asset_ids: list[str] = Field(
        default_factory=list,
        description="Raw video asset IDs whose analyzed clips should be mixed.",
    )
    goal: str = Field(default="general", description="Batch goal, such as sales or education.")

    def selected_raw_video_asset_ids(self) -> list[str]:
        """Return unique selected raw asset IDs from both request fields."""
        raw_ids = list(self.raw_video_asset_ids)
        if self.raw_video_asset_id:
            raw_ids.append(self.raw_video_asset_id)
        return list(dict.fromkeys(raw_ids))


class EditVersionResponse(BaseModel):
    """Edit version response returned by edit planning APIs."""

    id: str = Field(description="Unique edit version ID.")
    style_profile_id: str = Field(description="Style profile used by this edit version.")
    source_clip_ids_json: str = Field(description="JSON array of source clip segment IDs.")
    edit_plan_json_path: str = Field(description="Path to generated edit plan JSON.")
    output_file_path: str | None = Field(description="Rendered video path, when available.")
    status: EditVersionStatus = Field(description="Edit version lifecycle status.")
    created_at: datetime = Field(description="Time when the edit version was created.")

    @computed_field
    @property
    def generated_by(self) -> str:
        """Return the edit plan generation source from the artifact JSON."""
        try:
            artifact = json.loads(Path(self.edit_plan_json_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return "unknown"
        value = artifact.get("generated_by", "rule_based")
        return value if isinstance(value, str) else "unknown"

    model_config = {"from_attributes": True}


class EditPlanBatchResponse(BaseModel):
    """Response returned after candidate edit plans are generated."""

    versions: list[EditVersionResponse] = Field(description="Generated candidate edit versions.")
