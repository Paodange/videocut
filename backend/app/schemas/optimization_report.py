"""Optimization report API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class OptimizationReportCreateRequest(BaseModel):
    """Request used to generate an optimization report."""

    style_profile_id: str = Field(description="Style profile ID to optimize.")


class OptimizationReportResponse(BaseModel):
    """Optimization report response returned by report APIs."""

    id: str = Field(description="Unique optimization report ID.")
    style_profile_id: str = Field(description="Style profile associated with the report.")
    performance_record_ids_json: str = Field(description="JSON array of performance record IDs.")
    recommendations_json_path: str = Field(description="Path to generated recommendations JSON.")
    created_at: datetime = Field(description="Time when the report was created.")

    model_config = {"from_attributes": True}

