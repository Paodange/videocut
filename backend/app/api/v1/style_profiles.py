"""Style profile API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.file_responses import file_response
from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.schemas.style_profile import StyleProfileCreateRequest, StyleProfileResponse
from app.services.style_profiles import StyleProfileError, StyleProfileService

router = APIRouter()


def get_style_profile_service(db: Annotated[Session, Depends(get_db)]) -> StyleProfileService:
    """Create a style profile service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return StyleProfileService(db=db, storage_manager=StorageManager(settings.storage_root))


@router.post("", response_model=StyleProfileResponse, status_code=status.HTTP_201_CREATED)
def create_style_profile(
    request: StyleProfileCreateRequest,
    service: Annotated[StyleProfileService, Depends(get_style_profile_service)],
) -> StyleProfileResponse:
    """Create an account style profile from completed historical video analyses.

    Args:
        request: Source video IDs to include in the profile.
        service: Style profile service injected by FastAPI.
    """
    try:
        profile = service.create_profile(request.video_asset_ids)
    except StyleProfileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return StyleProfileResponse.model_validate(profile)


@router.get("", response_model=list[StyleProfileResponse])
def list_style_profiles(
    service: Annotated[StyleProfileService, Depends(get_style_profile_service)],
) -> list[StyleProfileResponse]:
    """List generated style profiles.

    Args:
        service: Style profile service injected by FastAPI.
    """
    return [StyleProfileResponse.model_validate(profile) for profile in service.list_profiles()]


@router.get("/{profile_id}", response_model=StyleProfileResponse)
def get_style_profile(
    profile_id: str,
    service: Annotated[StyleProfileService, Depends(get_style_profile_service)],
) -> StyleProfileResponse:
    """Get a single style profile by ID.

    Args:
        profile_id: Unique style profile ID.
        service: Style profile service injected by FastAPI.
    """
    profile = service.get_profile(profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Style profile not found.",
        )
    return StyleProfileResponse.model_validate(profile)


@router.get("/{profile_id}/download", response_class=FileResponse)
def download_style_profile(
    profile_id: str,
    service: Annotated[StyleProfileService, Depends(get_style_profile_service)],
) -> FileResponse:
    """Download a style profile JSON artifact.

    Args:
        profile_id: Unique style profile ID.
        service: Style profile service injected by FastAPI.
    """
    profile = service.get_profile(profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Style profile not found.",
        )
    return file_response(profile.profile_json_path)
