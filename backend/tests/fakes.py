"""Reusable test doubles for media-processing services."""

from pathlib import Path

from app.services.rendering import FFmpegEditRenderer
from app.services.video_analysis import (
    FasterWhisperTranscriber,
    FFmpegArtifactExtractor,
    FFmpegMediaInspector,
    KeyframeVisionAnalyzer,
)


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


class FakeTranscriber(FasterWhisperTranscriber):
    """Transcriber test double creating a richer transcript artifact."""

    def transcribe(self, audio_path: Path, transcript_path: Path) -> Path | None:
        """Create a fake transcript JSON file.

        Args:
            audio_path: Extracted audio path.
            transcript_path: Destination transcript JSON path.
        """
        transcript_path.parent.mkdir(parents=True, exist_ok=True)
        transcript_path.write_text(
            """
{
  "language": "zh",
  "language_probability": 0.98,
  "duration_seconds": 8.0,
  "segment_count": 2,
  "full_text": "前三秒直接说痛点。最后引导评论区领取清单。",
  "opening_text": "前三秒直接说痛点。",
  "ending_text": "最后引导评论区领取清单。",
  "segments": []
}
""".strip(),
            encoding="utf-8",
        )
        return transcript_path


class FakeVisionAnalyzer(KeyframeVisionAnalyzer):
    """Vision analyzer test double creating a visual summary artifact."""

    def analyze(
        self,
        video_asset_id: str,
        keyframe_paths: list[Path],
        output_path: Path,
    ) -> Path | None:
        """Create a fake keyframe visual analysis JSON file.

        Args:
            video_asset_id: Historical video asset ID.
            keyframe_paths: Extracted keyframe paths.
            output_path: Destination visual analysis JSON path.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            """
{
  "video_asset_id": "fake",
  "generated_by": "llm_vision",
  "visual_summary": {
    "dominant_layout": "close-up talking head",
    "subtitle_observations": {"present": true, "position": "bottom", "density": "high"},
    "editing_recommendations": ["keep subject centered"]
  }
}
""".strip(),
            encoding="utf-8",
        )
        return output_path


class FakeRenderer(FFmpegEditRenderer):
    """Renderer test double creating a small placeholder MP4 file."""

    def render(
        self,
        source_video_paths: dict[str, Path],
        edit_plan: dict,
        output_path: Path,
    ) -> Path:
        """Create a fake rendered video file.

        Args:
            source_video_paths: Raw source video paths used by the edit plan.
            edit_plan: Structured edit plan JSON payload.
            output_path: Destination MP4 path.
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake-rendered-video")
        return output_path
