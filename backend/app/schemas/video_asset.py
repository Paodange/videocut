"""Video asset API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.video_asset import VideoAssetType


class VideoAssetResponse(BaseModel):
    """Video asset response returned by asset APIs."""

    id: str = Field(description="Unique video asset ID.")
    type: VideoAssetType = Field(description="Video asset source type.")
    original_filename: str = Field(description="Original filename provided by the uploader.")
    file_path: str = Field(description="Local path where the uploaded file is stored.")
    content_type: str | None = Field(description="MIME content type reported by the client.")
    file_size: int = Field(description="Uploaded file size in bytes.")
    created_at: datetime = Field(description="Time when the asset record was created.")

    model_config = {"from_attributes": True}

