"""Optimization report API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.file_responses import file_response
from app.core.config import settings
from app.core.storage import StorageManager
from app.db.session import get_db
from app.schemas.optimization_report import (
    OptimizationReportCreateRequest,
    OptimizationReportResponse,
)
from app.services.optimization import OptimizationError, OptimizationReportService

router = APIRouter()


def get_optimization_report_service(
    db: Annotated[Session, Depends(get_db)],
) -> OptimizationReportService:
    """Create an optimization report service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return OptimizationReportService(db=db, storage_manager=StorageManager(settings.storage_root))


@router.post("", response_model=OptimizationReportResponse, status_code=status.HTTP_201_CREATED)
def create_optimization_report(
    request: OptimizationReportCreateRequest,
    service: Annotated[OptimizationReportService, Depends(get_optimization_report_service)],
) -> OptimizationReportResponse:
    """Create an optimization report for a style profile.

    Args:
        request: Style profile ID to optimize.
        service: Optimization report service injected by FastAPI.
    """
    try:
        report = service.create_report(request.style_profile_id)
    except OptimizationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return OptimizationReportResponse.model_validate(report)


@router.get("", response_model=list[OptimizationReportResponse])
def list_optimization_reports(
    service: Annotated[OptimizationReportService, Depends(get_optimization_report_service)],
    style_profile_id: Annotated[
        str | None,
        Query(description="Optional style profile ID filter."),
    ] = None,
) -> list[OptimizationReportResponse]:
    """List generated optimization reports.

    Args:
        service: Optimization report service injected by FastAPI.
        style_profile_id: Optional style profile ID filter.
    """
    return [
        OptimizationReportResponse.model_validate(report)
        for report in service.list_reports(style_profile_id)
    ]


@router.get("/{report_id}", response_model=OptimizationReportResponse)
def get_optimization_report(
    report_id: str,
    service: Annotated[OptimizationReportService, Depends(get_optimization_report_service)],
) -> OptimizationReportResponse:
    """Get a single optimization report by ID.

    Args:
        report_id: Unique optimization report ID.
        service: Optimization report service injected by FastAPI.
    """
    report = service.get_report(report_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization report not found.",
        )
    return OptimizationReportResponse.model_validate(report)


@router.get("/{report_id}/download", response_class=FileResponse)
def download_optimization_report(
    report_id: str,
    service: Annotated[OptimizationReportService, Depends(get_optimization_report_service)],
) -> FileResponse:
    """Download an optimization report JSON artifact.

    Args:
        report_id: Unique optimization report ID.
        service: Optimization report service injected by FastAPI.
    """
    report = service.get_report(report_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization report not found.",
        )
    return file_response(report.recommendations_json_path)
