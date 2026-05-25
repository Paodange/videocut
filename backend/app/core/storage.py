"""Local file storage helpers."""

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


class StorageManager:
    """Manage local directories and file paths for uploaded and generated media."""

    def __init__(self, storage_root: Path) -> None:
        """Create a storage manager.

        Args:
            storage_root: Root directory for project media storage.
        """
        self.storage_root = storage_root

    def ensure_layout(self) -> None:
        """Create the storage directory layout expected by the MVP pipeline."""
        for directory in (
            self.published_uploads_dir,
            self.raw_uploads_dir,
            self.audio_dir,
            self.keyframes_dir,
            self.transcripts_dir,
            self.analysis_dir,
            self.exports_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    @property
    def published_uploads_dir(self) -> Path:
        """Return the directory for uploaded historical published videos."""
        return self.storage_root / "uploads" / "published"

    @property
    def raw_uploads_dir(self) -> Path:
        """Return the directory for uploaded raw creator footage."""
        return self.storage_root / "uploads" / "raw"

    @property
    def audio_dir(self) -> Path:
        """Return the directory for extracted audio artifacts."""
        return self.storage_root / "derived" / "audio"

    @property
    def keyframes_dir(self) -> Path:
        """Return the directory for extracted keyframe artifacts."""
        return self.storage_root / "derived" / "keyframes"

    @property
    def transcripts_dir(self) -> Path:
        """Return the directory for transcription artifacts."""
        return self.storage_root / "derived" / "transcripts"

    @property
    def analysis_dir(self) -> Path:
        """Return the directory for structured analysis artifacts."""
        return self.storage_root / "derived" / "analysis"

    @property
    def exports_dir(self) -> Path:
        """Return the directory for exported edited videos."""
        return self.storage_root / "exports"

    def upload_dir_for(self, asset_type: str) -> Path:
        """Return the upload directory for a video asset type.

        Args:
            asset_type: Either `published` for historical videos or `raw` for source footage.

        Raises:
            ValueError: Raised when the asset type is unsupported.
        """
        if asset_type == "published":
            return self.published_uploads_dir
        if asset_type == "raw":
            return self.raw_uploads_dir
        raise ValueError(f"Unsupported asset type: {asset_type}")

    def build_upload_path(self, upload_file: UploadFile, asset_type: str) -> Path:
        """Build a collision-resistant destination path for an uploaded file.

        Args:
            upload_file: Uploaded video file from a FastAPI request.
            asset_type: Target video asset type.
        """
        original_name = Path(upload_file.filename or "video").name
        suffix = Path(original_name).suffix.lower()
        stem = Path(original_name).stem or "video"
        safe_stem = "".join(character if character.isalnum() else "-" for character in stem)
        file_name = f"{safe_stem}-{uuid4().hex}{suffix}"
        return self.upload_dir_for(asset_type) / file_name

