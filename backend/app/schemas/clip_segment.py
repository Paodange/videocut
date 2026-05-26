"""Raw clip segment API schemas."""

import json
from datetime import datetime

from pydantic import BaseModel, Field, computed_field


class ClipSegmentResponse(BaseModel):
    """Clip segment response returned by raw footage analysis APIs."""

    id: str = Field(description="Unique clip segment ID.")
    video_asset_id: str = Field(description="Raw video asset ID.")
    start_time: float = Field(description="Segment start time in seconds.")
    end_time: float = Field(description="Segment end time in seconds.")
    transcript: str = Field(description="Transcript text for the segment, when available.")
    scores_json: str = Field(description="JSON object containing segment scores.")
    tags_json: str = Field(description="JSON array containing segment tags.")
    recommended_usage: str = Field(description="Recommended use for the segment.")
    created_at: datetime = Field(description="Time when the segment was created.")

    @computed_field
    @property
    def score_source(self) -> str:
        """Return whether clip scores were produced by LLM or rule logic."""
        try:
            scores = json.loads(self.scores_json)
        except json.JSONDecodeError:
            return "unknown"
        value = scores.get("source", "rule_based")
        return value if isinstance(value, str) else "unknown"

    model_config = {"from_attributes": True}


class ClipInventoryResponse(BaseModel):
    """Response returned after raw footage is analyzed into segments."""

    video_asset_id: str = Field(description="Raw video asset ID.")
    inventory_json_path: str = Field(description="Path to generated clip inventory JSON.")
    segments: list[ClipSegmentResponse] = Field(description="Generated clip segments.")
