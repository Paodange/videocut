"""Edit version API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.edit_version import EditVersionStatus


class EditPlanCreateRequest(BaseModel):
    """Request used to generate candidate edit plans."""

    style_profile_id: str = Field(description="Style profile ID to guide the edit plans.")
    raw_video_asset_id: str = Field(description="Raw video asset ID with analyzed clip segments.")
    goal: str = Field(default="general", description="Batch goal, such as sales or education.")


class EditVersionResponse(BaseModel):
    """Edit version response returned by edit planning APIs."""

    id: str = Field(description="Unique edit version ID.")
    style_profile_id: str = Field(description="Style profile used by this edit version.")
    source_clip_ids_json: str = Field(description="JSON array of source clip segment IDs.")
    edit_plan_json_path: str = Field(description="Path to generated edit plan JSON.")
    output_file_path: str | None = Field(description="Rendered video path, when available.")
    status: EditVersionStatus = Field(description="Edit version lifecycle status.")
    created_at: datetime = Field(description="Time when the edit version was created.")

    model_config = {"from_attributes": True}


class EditPlanBatchResponse(BaseModel):
    """Response returned after candidate edit plans are generated."""

    versions: list[EditVersionResponse] = Field(description="Generated candidate edit versions.")

