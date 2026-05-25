"""Video asset API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.file_responses import file_response
from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.models.video_asset import VideoAssetType
from app.schemas.video_asset import VideoAssetResponse
from app.services.video_assets import VideoAssetService

router = APIRouter()


def get_video_asset_service(db: Annotated[Session, Depends(get_db)]) -> VideoAssetService:
    """Create a video asset service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return VideoAssetService(db=db, storage_manager=StorageManager(settings.storage_root))


@router.post("", response_model=VideoAssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_video_asset(
    file: Annotated[UploadFile, File(description="Video file to upload.")],
    asset_type: Annotated[
        VideoAssetType,
        Query(description="Video asset type: published historical video or raw footage."),
    ],
    service: Annotated[VideoAssetService, Depends(get_video_asset_service)],
) -> VideoAssetResponse:
    """Upload a video file and create a tracked video asset record.

    Args:
        file: Uploaded video file.
        asset_type: Source category for the uploaded video.
        service: Video asset service injected by FastAPI.
    """
    try:
        asset = await service.create_from_upload(file, asset_type)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return VideoAssetResponse.model_validate(asset)


@router.get("", response_model=list[VideoAssetResponse])
def list_video_assets(
    service: Annotated[VideoAssetService, Depends(get_video_asset_service)],
    asset_type: Annotated[
        VideoAssetType | None,
        Query(description="Optional source type filter."),
    ] = None,
) -> list[VideoAssetResponse]:
    """List uploaded video assets.

    Args:
        service: Video asset service injected by FastAPI.
        asset_type: Optional source category filter.
    """
    return [VideoAssetResponse.model_validate(asset) for asset in service.list_assets(asset_type)]


@router.get("/{asset_id}", response_model=VideoAssetResponse)
def get_video_asset(
    asset_id: str,
    service: Annotated[VideoAssetService, Depends(get_video_asset_service)],
) -> VideoAssetResponse:
    """Get a single video asset by ID.

    Args:
        asset_id: Unique asset ID.
        service: Video asset service injected by FastAPI.
    """
    asset = service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video asset not found.")
    return VideoAssetResponse.model_validate(asset)


@router.get("/{asset_id}/download", response_class=FileResponse)
def download_video_asset(
    asset_id: str,
    service: Annotated[VideoAssetService, Depends(get_video_asset_service)],
) -> FileResponse:
    """Download the original uploaded video file.

    Args:
        asset_id: Unique asset ID.
        service: Video asset service injected by FastAPI.
    """
    asset = service.get_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video asset not found.")
    return file_response(asset.file_path, asset.original_filename)
