"""Performance data API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class PerformanceRecordResponse(BaseModel):
    """Performance record response returned by data import APIs."""

    id: str = Field(description="Unique performance record ID.")
    edit_version_id: str = Field(description="Edit version associated with this record.")
    platform: str = Field(description="Source platform, such as douyin.")
    platform_video_id: str = Field(description="Platform video ID.")
    publish_time: str = Field(description="Publish time from the imported data.")
    views: int = Field(description="Video view count.")
    likes: int = Field(description="Like count.")
    comments: int = Field(description="Comment count.")
    shares: int = Field(description="Share count.")
    avg_watch_duration: float = Field(description="Average watch duration in seconds.")
    completion_rate: float = Field(description="Completion rate as a decimal or percentage.")
    raw_data_json: str = Field(description="Original normalized row data.")
    created_at: datetime = Field(description="Time when the record was imported.")

    model_config = {"from_attributes": True}


class PerformanceImportResponse(BaseModel):
    """Response returned after performance data import."""

    imported_count: int = Field(description="Number of imported performance records.")
    records: list[PerformanceRecordResponse] = Field(description="Imported records.")

