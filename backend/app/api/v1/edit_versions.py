"""Edit version API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.file_responses import file_response
from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.schemas.edit_version import (
    EditPlanBatchResponse,
    EditPlanCreateRequest,
    EditVersionResponse,
)
from app.services.edit_planning import EditPlanningError, EditPlanningService
from app.services.rendering import EditRenderingService, RenderingError

router = APIRouter()


def get_edit_planning_service(db: Annotated[Session, Depends(get_db)]) -> EditPlanningService:
    """Create an edit planning service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return EditPlanningService(db=db, storage_manager=StorageManager(settings.storage_root))


def get_edit_rendering_service(db: Annotated[Session, Depends(get_db)]) -> EditRenderingService:
    """Create an edit rendering service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return EditRenderingService(db=db, storage_manager=StorageManager(settings.storage_root))


@router.post("", response_model=EditPlanBatchResponse, status_code=status.HTTP_201_CREATED)
def create_edit_versions(
    request: EditPlanCreateRequest,
    service: Annotated[EditPlanningService, Depends(get_edit_planning_service)],
) -> EditPlanBatchResponse:
    """Create three candidate edit versions.

    Args:
        request: Style profile, raw video, and goal used for edit planning.
        service: Edit planning service injected by FastAPI.
    """
    try:
        versions = service.create_candidate_plans(
            style_profile_id=request.style_profile_id,
            raw_video_asset_ids=request.selected_raw_video_asset_ids(),
            goal=request.goal,
        )
    except EditPlanningError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EditPlanBatchResponse(
        versions=[EditVersionResponse.model_validate(version) for version in versions]
    )


@router.get("", response_model=list[EditVersionResponse])
def list_edit_versions(
    service: Annotated[EditPlanningService, Depends(get_edit_planning_service)],
    style_profile_id: Annotated[
        str | None,
        Query(description="Optional style profile ID filter."),
    ] = None,
) -> list[EditVersionResponse]:
    """List generated edit versions.

    Args:
        service: Edit planning service injected by FastAPI.
        style_profile_id: Optional style profile ID filter.
    """
    return [
        EditVersionResponse.model_validate(version)
        for version in service.list_versions(style_profile_id)
    ]


@router.get("/{version_id}", response_model=EditVersionResponse)
def get_edit_version(
    version_id: str,
    service: Annotated[EditPlanningService, Depends(get_edit_planning_service)],
) -> EditVersionResponse:
    """Get a single edit version by ID.

    Args:
        version_id: Unique edit version ID.
        service: Edit planning service injected by FastAPI.
    """
    version = service.get_version(version_id)
    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Edit version not found.",
        )
    return EditVersionResponse.model_validate(version)


@router.post("/{version_id}/render", response_model=EditVersionResponse)
def render_edit_version(
    version_id: str,
    service: Annotated[EditRenderingService, Depends(get_edit_rendering_service)],
) -> EditVersionResponse:
    """Render a planned edit version into a video file.

    Args:
        version_id: Unique edit version ID.
        service: Edit rendering service injected by FastAPI.
    """
    try:
        version = service.render_version(version_id)
    except RenderingError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EditVersionResponse.model_validate(version)


@router.get("/{version_id}/plan", response_class=FileResponse)
def download_edit_plan(
    version_id: str,
    service: Annotated[EditPlanningService, Depends(get_edit_planning_service)],
) -> FileResponse:
    """Download the edit plan JSON artifact for an edit version.

    Args:
        version_id: Unique edit version ID.
        service: Edit planning service injected by FastAPI.
    """
    version = service.get_version(version_id)
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edit version not found.")
    return file_response(version.edit_plan_json_path)


@router.get("/{version_id}/download", response_class=FileResponse)
def download_rendered_video(
    version_id: str,
    service: Annotated[EditPlanningService, Depends(get_edit_planning_service)],
) -> FileResponse:
    """Download the rendered video file for an edit version.

    Args:
        version_id: Unique edit version ID.
        service: Edit planning service injected by FastAPI.
    """
    version = service.get_version(version_id)
    if version is None or version.output_file_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rendered video not found.",
        )
    return file_response(version.output_file_path)
