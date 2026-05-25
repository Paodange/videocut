"""Video asset management services."""

from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.models.video_asset import VideoAsset, VideoAssetType


class VideoAssetService:
    """Service for storing uploaded videos and reading video asset records."""

    def __init__(self, db: Session, storage_manager: StorageManager) -> None:
        """Create a video asset service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build destination paths.
        """
        self.db = db
        self.storage_manager = storage_manager

    async def create_from_upload(
        self,
        upload_file: UploadFile,
        asset_type: VideoAssetType,
    ) -> VideoAsset:
        """Persist an uploaded video file and create its database record.

        Args:
            upload_file: Video file uploaded through FastAPI.
            asset_type: Source category for the uploaded video.

        Raises:
            ValueError: Raised when the uploaded filename has an unsupported extension.

        Returns:
            Created video asset database model.
        """
        self._validate_video_extension(upload_file)
        destination_path = self.storage_manager.build_upload_path(upload_file, asset_type.value)
        file_size = await self._save_upload_file(upload_file, destination_path)

        asset = VideoAsset(
            type=asset_type,
            original_filename=Path(upload_file.filename or "video").name,
            file_path=str(destination_path),
            content_type=upload_file.content_type,
            file_size=file_size,
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def list_assets(self, asset_type: VideoAssetType | None = None) -> list[VideoAsset]:
        """Return video assets, optionally filtered by source type.

        Args:
            asset_type: Optional source category filter.
        """
        statement = select(VideoAsset).order_by(VideoAsset.created_at.desc())
        if asset_type is not None:
            statement = statement.where(VideoAsset.type == asset_type)
        return list(self.db.scalars(statement).all())

    def get_asset(self, asset_id: str) -> VideoAsset | None:
        """Return a single video asset by ID.

        Args:
            asset_id: Unique asset ID.
        """
        return self.db.get(VideoAsset, asset_id)

    def _validate_video_extension(self, upload_file: UploadFile) -> None:
        """Validate that the uploaded file extension is accepted by the MVP."""
        suffix = Path(upload_file.filename or "").suffix.lower()
        if suffix not in settings.allowed_video_extensions:
            supported = ", ".join(sorted(settings.allowed_video_extensions))
            raise ValueError(f"Unsupported video extension '{suffix}'. Supported: {supported}")

    async def _save_upload_file(self, upload_file: UploadFile, destination_path: Path) -> int:
        """Save an uploaded file to disk and return the number of written bytes."""
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        written_size = 0
        with destination_path.open("wb") as output_file:
            while chunk := await upload_file.read(1024 * 1024):
                written_size += len(chunk)
                output_file.write(chunk)
        await upload_file.close()
        return written_size

