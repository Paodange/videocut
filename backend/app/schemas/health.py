"""Health API schemas."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response returned by the health check endpoint."""

    status: str = Field(description="Current service health status.")

