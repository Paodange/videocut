"""Raw clip analysis API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.schemas.clip_segment import ClipInventoryResponse, ClipSegmentResponse
from app.services.clip_analysis import ClipAnalysisError, RawClipAnalysisService

router = APIRouter()


def get_raw_clip_analysis_service(
    db: Annotated[Session, Depends(get_db)],
) -> RawClipAnalysisService:
    """Create a raw clip analysis service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return RawClipAnalysisService(db=db, storage_manager=StorageManager(settings.storage_root))


@router.post("/raw/{asset_id}", response_model=ClipInventoryResponse)
def analyze_raw_video(
    asset_id: str,
    service: Annotated[RawClipAnalysisService, Depends(get_raw_clip_analysis_service)],
) -> ClipInventoryResponse:
    """Analyze raw creator footage into clip segments.

    Args:
        asset_id: Unique raw video asset ID.
        service: Raw clip analysis service injected by FastAPI.
    """
    try:
        inventory_path, segments = service.analyze(asset_id)
    except ClipAnalysisError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ClipInventoryResponse(
        video_asset_id=asset_id,
        inventory_json_path=str(inventory_path),
        segments=[ClipSegmentResponse.model_validate(segment) for segment in segments],
    )


@router.get("", response_model=list[ClipSegmentResponse])
def list_clip_segments(
    service: Annotated[RawClipAnalysisService, Depends(get_raw_clip_analysis_service)],
    video_asset_id: Annotated[
        str | None,
        Query(description="Optional raw video asset ID filter."),
    ] = None,
) -> list[ClipSegmentResponse]:
    """List raw footage clip segments.

    Args:
        service: Raw clip analysis service injected by FastAPI.
        video_asset_id: Optional raw video asset ID filter.
    """
    return [
        ClipSegmentResponse.model_validate(segment)
        for segment in service.list_segments(video_asset_id)
    ]

