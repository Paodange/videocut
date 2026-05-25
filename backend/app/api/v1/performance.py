"""Performance data import API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.performance_record import PerformanceImportResponse, PerformanceRecordResponse
from app.services.performance_import import PerformanceImportError, PerformanceImportService

router = APIRouter()


def get_performance_import_service(
    db: Annotated[Session, Depends(get_db)],
) -> PerformanceImportService:
    """Create a performance import service for request handlers.

    Args:
        db: Database session injected by FastAPI.
    """
    return PerformanceImportService(db=db)


@router.post("/import", response_model=PerformanceImportResponse)
async def import_performance_file(
    file: Annotated[UploadFile, File(description="CSV or XLSX performance data file.")],
    service: Annotated[PerformanceImportService, Depends(get_performance_import_service)],
) -> PerformanceImportResponse:
    """Import Douyin performance data from a CSV or Excel file.

    Args:
        file: Uploaded performance data file.
        service: Performance import service injected by FastAPI.
    """
    try:
        records = service.import_file(file.filename or "performance.csv", await file.read())
    except PerformanceImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        await file.close()
    return PerformanceImportResponse(
        imported_count=len(records),
        records=[PerformanceRecordResponse.model_validate(record) for record in records],
    )


@router.get("", response_model=list[PerformanceRecordResponse])
def list_performance_records(
    service: Annotated[PerformanceImportService, Depends(get_performance_import_service)],
    edit_version_id: Annotated[
        str | None,
        Query(description="Optional edit version ID filter."),
    ] = None,
) -> list[PerformanceRecordResponse]:
    """List imported performance records.

    Args:
        service: Performance import service injected by FastAPI.
        edit_version_id: Optional edit version ID filter.
    """
    return [
        PerformanceRecordResponse.model_validate(record)
        for record in service.list_records(edit_version_id)
    ]

