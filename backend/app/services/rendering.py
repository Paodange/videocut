"""Video rendering services for edit versions."""

import json
import subprocess
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.models.edit_version import EditVersion, EditVersionStatus
from app.models.video_asset import VideoAsset


class RenderingError(RuntimeError):
    """Raised when an edit version cannot be rendered."""


class FFmpegEditRenderer:
    """Render edit plans into vertical MP4 videos with FFmpeg."""

    def __init__(self, ffmpeg_path: str | None = None) -> None:
        """Create an FFmpeg edit renderer.

        Args:
            ffmpeg_path: FFmpeg executable path or command name.
        """
        self.ffmpeg_path = ffmpeg_path or settings.ffmpeg_path

    def render(
        self,
        source_video_paths: dict[str, Path],
        edit_plan: dict,
        output_path: Path,
    ) -> Path:
        """Render an edit plan from a source video into an MP4 file.

        Args:
            source_video_paths: Raw video asset IDs mapped to source paths.
            edit_plan: Structured edit plan JSON payload.
            output_path: Destination MP4 path.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir = output_path.parent / f"{output_path.stem}-parts"
        work_dir.mkdir(parents=True, exist_ok=True)
        part_paths = self._render_parts(source_video_paths, edit_plan, work_dir)
        if not part_paths:
            raise RenderingError("Edit plan contains no clip sequence.")
        concat_file = work_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{path.as_posix()}'" for path in part_paths),
            encoding="utf-8",
        )
        command = [
            self.ffmpeg_path,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        self._run(command, "Video concat failed.")
        return output_path

    def _render_parts(
        self,
        source_video_paths: dict[str, Path],
        edit_plan: dict,
        work_dir: Path,
    ) -> list[Path]:
        """Render every clip sequence item into an intermediate vertical MP4."""
        part_paths: list[Path] = []
        default_asset_id = edit_plan.get("raw_video_asset_id")
        for index, clip in enumerate(edit_plan.get("clip_sequence", []), start=1):
            video_asset_id = clip.get("video_asset_id") or default_asset_id
            source_video_path = source_video_paths.get(video_asset_id)
            if source_video_path is None:
                raise RenderingError(f"Missing source video for clip segment {index}.")
            start_time = str(clip["start_time"])
            end_time = str(clip["end_time"])
            part_path = work_dir / f"part-{index:03d}.mp4"
            command = [
                self.ffmpeg_path,
                "-y",
                "-ss",
                start_time,
                "-to",
                end_time,
                "-i",
                str(source_video_path),
                "-vf",
                (
                    "scale=1080:1920:force_original_aspect_ratio=decrease,"
                    "pad=1080:1920:(ow-iw)/2:(oh-ih)/2"
                ),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-shortest",
                str(part_path),
            ]
            self._run(command, f"Clip render failed for segment {index}.")
            part_paths.append(part_path)
        return part_paths

    def _run(self, command: list[str], error_message: str) -> None:
        """Run an FFmpeg command and raise a domain error on failure."""
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RenderingError(f"{error_message} {detail}".strip())


class EditRenderingService:
    """Render planned edit versions and update their database state."""

    def __init__(
        self,
        db: Session,
        storage_manager: StorageManager,
        renderer: FFmpegEditRenderer | None = None,
    ) -> None:
        """Create an edit rendering service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build output paths.
            renderer: Optional renderer implementation.
        """
        self.db = db
        self.storage_manager = storage_manager
        self.renderer = renderer or FFmpegEditRenderer()

    def render_version(self, version_id: str) -> EditVersion:
        """Render an edit version and update its output path.

        Args:
            version_id: Unique edit version ID.

        Raises:
            RenderingError: Raised when the version, source asset, or rendering fails.
        """
        version = self.db.get(EditVersion, version_id)
        if version is None:
            raise RenderingError("Edit version not found.")

        edit_plan = self._read_json(Path(version.edit_plan_json_path))
        raw_video_asset_ids = edit_plan.get("raw_video_asset_ids") or [
            edit_plan.get("raw_video_asset_id")
        ]
        raw_video_asset_ids = [asset_id for asset_id in raw_video_asset_ids if asset_id]
        if not raw_video_asset_ids:
            raise RenderingError("Edit plan does not include a raw video asset ID.")

        source_paths: dict[str, Path] = {}
        for asset_id in raw_video_asset_ids:
            asset = self.db.get(VideoAsset, asset_id)
            if asset is None:
                raise RenderingError(f"Raw video asset not found: {asset_id}")
            source_paths[asset_id] = Path(asset.file_path)

        output_path = self.storage_manager.exports_dir / f"{version.id}.mp4"
        try:
            rendered_path = self.renderer.render(source_paths, edit_plan, output_path)
        except Exception as exc:
            version.status = EditVersionStatus.FAILED
            self.db.commit()
            raise RenderingError(str(exc)) from exc

        version.output_file_path = str(rendered_path)
        version.status = EditVersionStatus.RENDERED
        self.db.commit()
        self.db.refresh(version)
        return version

    def _read_json(self, path: Path) -> dict:
        """Read an edit plan JSON artifact from disk."""
        return json.loads(path.read_text(encoding="utf-8"))
