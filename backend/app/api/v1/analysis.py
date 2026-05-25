"""Video analysis API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.file_responses import file_response, zip_directory
from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.schemas.video_analysis import VideoAnalysisResponse
from app.services.video_analysis import PublishedVideoAnalysisService, VideoAnalysisError

router = APIRouter()


def get_published_video_analysis_service(
    db: Annotated[Session, Depends(get_db)],
) -> PublishedVideoAnalysisService:
    """Create a published video analysis service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return PublishedVideoAnalysisService(
        db=db,
        storage_manager=StorageManager(settings.storage_root),
    )


@router.post(
    "/published/{asset_id}",
    response_model=VideoAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def analyze_published_video(
    asset_id: str,
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
) -> VideoAnalysisResponse:
    """Analyze a historical published video asset.

    Args:
        asset_id: Unique video asset ID.
        service: Published video analysis service injected by FastAPI.
    """
    try:
        analysis = service.analyze(asset_id)
    except VideoAnalysisError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return VideoAnalysisResponse.model_validate(analysis)


@router.get("", response_model=list[VideoAnalysisResponse])
def list_video_analyses(
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
    video_asset_id: Annotated[
        str | None,
        Query(description="Optional video asset ID filter."),
    ] = None,
) -> list[VideoAnalysisResponse]:
    """List video analysis records.

    Args:
        service: Published video analysis service injected by FastAPI.
        video_asset_id: Optional video asset ID filter.
    """
    return [
        VideoAnalysisResponse.model_validate(analysis)
        for analysis in service.list_analyses(video_asset_id)
    ]


@router.get("/{analysis_id}", response_model=VideoAnalysisResponse)
def get_video_analysis(
    analysis_id: str,
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
) -> VideoAnalysisResponse:
    """Get a single video analysis by ID.

    Args:
        analysis_id: Unique analysis ID.
        service: Published video analysis service injected by FastAPI.
    """
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video analysis not found.",
        )
    return VideoAnalysisResponse.model_validate(analysis)


@router.get("/{analysis_id}/artifact", response_class=FileResponse)
def download_video_analysis_artifact(
    analysis_id: str,
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
) -> FileResponse:
    """Download the structured analysis JSON artifact.

    Args:
        analysis_id: Unique analysis ID.
        service: Published video analysis service injected by FastAPI.
    """
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video analysis not found.",
        )
    return file_response(analysis.analysis_json_path)


@router.get("/{analysis_id}/audio", response_class=FileResponse)
def download_video_analysis_audio(
    analysis_id: str,
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
) -> FileResponse:
    """Download extracted audio for a video analysis.

    Args:
        analysis_id: Unique analysis ID.
        service: Published video analysis service injected by FastAPI.
    """
    analysis = service.get_analysis(analysis_id)
    if analysis is None or analysis.audio_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found.")
    return file_response(analysis.audio_path)


@router.get("/{analysis_id}/keyframes", response_class=FileResponse)
def download_video_analysis_keyframes(
    analysis_id: str,
    service: Annotated[
        PublishedVideoAnalysisService,
        Depends(get_published_video_analysis_service),
    ],
) -> FileResponse:
    """Download extracted keyframes as a zip archive.

    Args:
        analysis_id: Unique analysis ID.
        service: Published video analysis service injected by FastAPI.
    """
    analysis = service.get_analysis(analysis_id)
    if analysis is None or analysis.keyframes_dir is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Keyframes not found.")
    archive_path = zip_directory(analysis.keyframes_dir, f"{analysis.id}-keyframes")
    return file_response(archive_path)
