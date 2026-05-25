"""Reusable test doubles for media-processing services."""

from pathlib import Path

from app.services.rendering import FFmpegEditRenderer
from app.services.video_analysis import FFmpegArtifactExtractor, FFmpegMediaInspector


class FakeInspector(FFmpegMediaInspector):
    """Media inspector test double returning predictable probe data."""

    def probe(self, file_path: Path) -> dict:
        """Return predictable metadata without invoking ffprobe.

        Args:
            file_path: Local video file path.
        """
        return {
            "format": {"duration": "12.5"},
            "streams": [
                {
                    "codec_type": "video",
                    "width": 1080,
                    "height": 1920,
                    "avg_frame_rate": "30/1",
                },
                {"codec_type": "audio"},
            ],
        }


class FakeExtractor(FFmpegArtifactExtractor):
    """Artifact extractor test double creating small placeholder files."""

    def extract_audio(self, source_path: Path, audio_path: Path) -> Path:
        """Create a fake WAV file.

        Args:
            source_path: Local video file path.
            audio_path: Destination WAV path.
        """
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        audio_path.write_bytes(b"fake-audio")
        return audio_path

    def extract_keyframes(
        self,
        source_path: Path,
        keyframes_dir: Path,
        frame_interval_seconds: int = 5,
        max_frames: int = 12,
    ) -> list[Path]:
        """Create fake keyframe image files.

        Args:
            source_path: Local video file path.
            keyframes_dir: Directory where fake keyframes should be written.
            frame_interval_seconds: Unused sampling interval.
            max_frames: Unused maximum frame count.
        """
        keyframes_dir.mkdir(parents=True, exist_ok=True)
        keyframe_path = keyframes_dir / "frame-001.jpg"
        keyframe_path.write_bytes(b"fake-keyframe")
        return [keyframe_path]


class FakeRenderer(FFmpegEditRenderer):
    """Renderer test double creating a small placeholder MP4 file."""

    def render(self, source_video_path: Path, edit_plan: dict, output_path: Path) -> Path:
        """Create a fake rendered video file.

        Args:
            source_video_path: Raw source video path used by the edit plan.
            edit_plan: Structured edit plan JSON payload.
            output_path: Destination MP4 path.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake-rendered-video")
        return output_path
