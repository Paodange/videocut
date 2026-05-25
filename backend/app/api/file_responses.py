"""Helpers for returning local files from API routes."""

import shutil
from pathlib import Path

from fastapi import HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import settings


def file_response(path: str | Path, filename: str | None = None) -> FileResponse:
    """Return a local file response after verifying the file exists.

    Args:
        path: Local file path controlled by the application.
        filename: Optional download filename.

    Raises:
        HTTPException: Raised when the file does not exist.
    """
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return FileResponse(path=file_path, filename=filename or file_path.name)


def zip_directory(directory: str | Path, archive_name: str) -> Path:
    """Create a zip archive for a directory and return the zip path.

    Args:
        directory: Directory controlled by the application.
        archive_name: Archive file stem.
    """
    directory_path = Path(directory)
    if not directory_path.exists() or not directory_path.is_dir():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Directory not found.")
    archive_base = settings.storage_root / "derived" / "downloads" / archive_name
    archive_base.parent.mkdir(parents=True, exist_ok=True)
    archive_path = archive_base.with_suffix(".zip")
    if archive_path.exists():
        archive_path.unlink()
    shutil.make_archive(str(archive_base), "zip", directory_path)
    return archive_path

