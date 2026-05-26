"""Video analysis services powered by FFmpeg command-line tools."""

import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.models.video_analysis import VideoAnalysis, VideoAnalysisStatus
from app.models.video_asset import VideoAsset, VideoAssetType
from app.schemas.video_analysis import VideoAnalysisArtifact
from app.services.llm.client import LlmError, OpenAICompatibleJsonClient
from app.services.llm.prompts import (
    KEYFRAME_VISION_SYSTEM_PROMPT,
    build_keyframe_vision_prompt,
)


class VideoAnalysisError(RuntimeError):
    """Raised when a video analysis step cannot be completed."""


class FFmpegMediaInspector:
    """Read media metadata using ffprobe."""

    def __init__(self, ffprobe_path: str | None = None) -> None:
        """Create a media inspector.

        Args:
            ffprobe_path: ffprobe executable path or command name.
        """
        self.ffprobe_path = ffprobe_path or settings.ffprobe_path

    def probe(self, file_path: Path) -> dict:
        """Return ffprobe JSON metadata for a media file.

        Args:
            file_path: Local video file path.

        Raises:
            VideoAnalysisError: Raised when ffprobe fails or returns invalid JSON.
        """
        command = [
            self.ffprobe_path,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(file_path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise VideoAnalysisError(result.stderr.strip() or "ffprobe failed.")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise VideoAnalysisError("ffprobe returned invalid JSON.") from exc


class FFmpegArtifactExtractor:
    """Create derived media artifacts with FFmpeg."""

    def __init__(self, ffmpeg_path: str | None = None) -> None:
        """Create an FFmpeg artifact extractor.

        Args:
            ffmpeg_path: FFmpeg executable path or command name.
        """
        self.ffmpeg_path = ffmpeg_path or settings.ffmpeg_path

    def extract_audio(self, source_path: Path, audio_path: Path) -> Path:
        """Extract a mono WAV audio file from a source video.

        Args:
            source_path: Local video file path.
            audio_path: Destination WAV path.
        """
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            self.ffmpeg_path,
            "-y",
            "-i",
            str(source_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(audio_path),
        ]
        self._run(command, "Audio extraction failed.")
        return audio_path

    def extract_keyframes(
        self,
        source_path: Path,
        keyframes_dir: Path,
        frame_interval_seconds: int = 5,
        max_frames: int = 12,
    ) -> list[Path]:
        """Extract evenly sampled keyframes from a source video.

        Args:
            source_path: Local video file path.
            keyframes_dir: Directory where JPEG frames should be written.
            frame_interval_seconds: Seconds between sampled frames.
            max_frames: Maximum number of keyframes to keep.
        """
        keyframes_dir.mkdir(parents=True, exist_ok=True)
        output_pattern = keyframes_dir / "frame-%03d.jpg"
        command = [
            self.ffmpeg_path,
            "-y",
            "-i",
            str(source_path),
            "-vf",
            f"fps=1/{frame_interval_seconds}",
            "-frames:v",
            str(max_frames),
            "-q:v",
            "3",
            str(output_pattern),
        ]
        self._run(command, "Keyframe extraction failed.")
        return sorted(keyframes_dir.glob("frame-*.jpg"))

    def _run(self, command: list[str], error_message: str) -> None:
        """Run an FFmpeg command and raise a domain error on failure."""
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise VideoAnalysisError(f"{error_message} {detail}".strip())


class FasterWhisperTranscriber:
    """Generate transcript JSON with faster-whisper when enabled."""

    def __init__(self, model_name: str | None = None) -> None:
        """Create a faster-whisper transcriber.

        Args:
            model_name: faster-whisper model name or local model path.
        """
        self.model_name = model_name or settings.transcription_model

    def transcribe(self, audio_path: Path, transcript_path: Path) -> Path | None:
        """Transcribe an audio file into JSON.

        Args:
            audio_path: Extracted WAV audio path.
            transcript_path: Destination transcript JSON path.
        """
        if not settings.enable_transcription:
            return None
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise VideoAnalysisError(
                "faster-whisper is not installed. Disable transcription or install it."
            ) from exc

        model = WhisperModel(self.model_name, device="auto", compute_type="auto")
        segments, info = model.transcribe(
            str(audio_path),
            vad_filter=True,
            beam_size=5,
            word_timestamps=True,
            initial_prompt="这是一条中文短视频口播内容，请准确转写口语、数字、产品名和行动号召。",
        )
        segment_payloads = [
            {
                "start": round(segment.start, 3),
                "end": round(segment.end, 3),
                "text": segment.text.strip(),
                "words": [
                    {
                        "start": round(word.start, 3),
                        "end": round(word.end, 3),
                        "word": word.word.strip(),
                        "probability": round(word.probability, 4),
                    }
                    for word in (segment.words or [])
                ],
            }
            for segment in segments
        ]
        full_text = " ".join(segment["text"] for segment in segment_payloads if segment["text"])
        payload = {
            "language": info.language,
            "language_probability": info.language_probability,
            "duration_seconds": segment_payloads[-1]["end"] if segment_payloads else 0,
            "segment_count": len(segment_payloads),
            "full_text": full_text,
            "opening_text": self._window_text(segment_payloads, 0, 3),
            "ending_text": self._ending_text(segment_payloads, window_seconds=3),
            "segments": segment_payloads,
        }
        transcript_path.parent.mkdir(parents=True, exist_ok=True)
        transcript_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return transcript_path

    def _window_text(self, segments: list[dict], start: float, end: float) -> str:
        """Return transcript text that overlaps a time window."""
        return " ".join(
            str(segment["text"])
            for segment in segments
            if float(segment["end"]) > start and float(segment["start"]) < end
        ).strip()

    def _ending_text(self, segments: list[dict], window_seconds: float) -> str:
        """Return transcript text from the final window of the transcript."""
        if not segments:
            return ""
        end_time = float(segments[-1]["end"])
        return self._window_text(segments, max(0, end_time - window_seconds), end_time)


class KeyframeVisionAnalyzer:
    """Analyze sampled keyframes with an OpenAI-compatible vision model."""

    def __init__(
        self,
        llm_client: OpenAICompatibleJsonClient | None = None,
        max_frames: int = 6,
    ) -> None:
        """Create a keyframe vision analyzer.

        Args:
            llm_client: Optional OpenAI-compatible JSON client.
            max_frames: Maximum keyframes sent to the model.
        """
        self.llm_client = llm_client or OpenAICompatibleJsonClient()
        self.max_frames = max_frames

    def analyze(
        self,
        video_asset_id: str,
        keyframe_paths: list[Path],
        output_path: Path,
    ) -> Path | None:
        """Analyze keyframes and write a visual summary JSON artifact.

        Args:
            video_asset_id: Historical video asset ID.
            keyframe_paths: Extracted keyframe image paths.
            output_path: Destination visual analysis JSON path.
        """
        if not settings.enable_visual_analysis or not settings.llm_enabled:
            return None
        selected_paths = keyframe_paths[: self.max_frames]
        if not selected_paths:
            return None
        prompt = build_keyframe_vision_prompt(video_asset_id, len(selected_paths))
        try:
            response = self.llm_client.generate_json_with_images(
                KEYFRAME_VISION_SYSTEM_PROMPT,
                prompt,
                selected_paths,
            )
            payload = {
                "video_asset_id": video_asset_id,
                "keyframes": [str(path) for path in selected_paths],
                "generated_by": "llm_vision",
                "visual_summary": response,
                "created_at": datetime.now(UTC).isoformat(),
            }
        except (LlmError, OSError, ValueError) as exc:
            payload = {
                "video_asset_id": video_asset_id,
                "keyframes": [str(path) for path in selected_paths],
                "generated_by": "llm_vision",
                "error": str(exc),
                "created_at": datetime.now(UTC).isoformat(),
            }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path


class PySceneDetectSceneDetector:
    """Detect scene boundaries with PySceneDetect when enabled."""

    def detect(self, source_path: Path, scene_json_path: Path) -> Path | None:
        """Detect scene boundaries and write JSON.

        Args:
            source_path: Local source video path.
            scene_json_path: Destination scene detection JSON path.
        """
        if not settings.enable_scene_detection:
            return None
        try:
            from scenedetect import ContentDetector, SceneManager, open_video
        except ImportError as exc:
            raise VideoAnalysisError(
                "PySceneDetect is not installed. Disable scene detection or install it."
            ) from exc

        video = open_video(str(source_path))
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector())
        scene_manager.detect_scenes(video)
        scenes = scene_manager.get_scene_list()
        payload = {
            "scene_count": len(scenes),
            "scenes": [
                {
                    "start_seconds": start.get_seconds(),
                    "end_seconds": end.get_seconds(),
                    "duration_seconds": end.get_seconds() - start.get_seconds(),
                }
                for start, end in scenes
            ],
        }
        scene_json_path.parent.mkdir(parents=True, exist_ok=True)
        scene_json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return scene_json_path


class PublishedVideoAnalysisService:
    """Analyze historical published videos into inspectable media artifacts."""

    def __init__(
        self,
        db: Session,
        storage_manager: StorageManager,
        inspector: FFmpegMediaInspector | None = None,
        extractor: FFmpegArtifactExtractor | None = None,
        transcriber: FasterWhisperTranscriber | None = None,
        scene_detector: PySceneDetectSceneDetector | None = None,
        visual_analyzer: KeyframeVisionAnalyzer | None = None,
    ) -> None:
        """Create a published video analysis service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build artifact paths.
            inspector: Optional media metadata reader.
            extractor: Optional media artifact extractor.
            transcriber: Optional audio transcriber.
            scene_detector: Optional scene boundary detector.
            visual_analyzer: Optional keyframe visual analyzer.
        """
        self.db = db
        self.storage_manager = storage_manager
        self.inspector = inspector or FFmpegMediaInspector()
        self.extractor = extractor or FFmpegArtifactExtractor()
        self.transcriber = transcriber or FasterWhisperTranscriber()
        self.scene_detector = scene_detector or PySceneDetectSceneDetector()
        self.visual_analyzer = visual_analyzer or KeyframeVisionAnalyzer()

    def analyze(self, video_asset_id: str) -> VideoAnalysis:
        """Analyze a published video asset and persist the result.

        Args:
            video_asset_id: Uploaded historical video asset ID.

        Raises:
            VideoAnalysisError: Raised when the asset is missing, not published, or analysis fails.
        """
        asset = self.db.get(VideoAsset, video_asset_id)
        if asset is None:
            raise VideoAnalysisError("Video asset not found.")
        if asset.type != VideoAssetType.PUBLISHED:
            raise VideoAnalysisError("Only published video assets can use this analyzer.")

        source_path = Path(asset.file_path)
        analysis_id = self._build_analysis_id(video_asset_id)
        analysis_json_path = self.storage_manager.analysis_dir / f"{analysis_id}.json"
        audio_path = self.storage_manager.audio_dir / f"{analysis_id}.wav"
        keyframes_dir = self.storage_manager.keyframes_dir / analysis_id
        transcript_json_path = (
            self.storage_manager.transcripts_dir / f"{analysis_id}.transcript.json"
        )
        scene_json_path = self.storage_manager.analysis_dir / f"{analysis_id}.scenes.json"
        visual_json_path = self.storage_manager.analysis_dir / f"{analysis_id}.visual.json"

        try:
            warnings: list[str] = []
            probe_data = self.inspector.probe(source_path)
            media_summary = self._summarize_probe(probe_data)
            extracted_audio_path = (
                self.extractor.extract_audio(source_path, audio_path)
                if media_summary["has_audio"]
                else None
            )
            transcript_path = self._run_optional_step(
                "transcription",
                lambda: (
                    self.transcriber.transcribe(extracted_audio_path, transcript_json_path)
                    if extracted_audio_path
                    else None
                ),
                warnings,
            )
            keyframes = self.extractor.extract_keyframes(source_path, keyframes_dir)
            scene_detection_path = self._run_optional_step(
                "scene detection",
                lambda: self.scene_detector.detect(source_path, scene_json_path),
                warnings,
            )
            visual_analysis_path = self._run_optional_step(
                "keyframe visual analysis",
                lambda: self.visual_analyzer.analyze(
                    asset.id,
                    keyframes,
                    visual_json_path,
                ),
                warnings,
            )
            artifact = VideoAnalysisArtifact(
                video_asset_id=asset.id,
                source_file_path=str(source_path),
                duration_seconds=media_summary["duration_seconds"],
                width=media_summary["width"],
                height=media_summary["height"],
                frame_rate=media_summary["frame_rate"],
                has_audio=media_summary["has_audio"],
                audio_path=str(extracted_audio_path) if extracted_audio_path else None,
                transcript_json_path=str(transcript_path) if transcript_path else None,
                scene_detection_json_path=(
                    str(scene_detection_path) if scene_detection_path else None
                ),
                visual_analysis_json_path=(
                    str(visual_analysis_path) if visual_analysis_path else None
                ),
                keyframes=[str(path) for path in keyframes],
                warnings=warnings,
                created_at=datetime.now(UTC),
            )
            self._write_json(analysis_json_path, artifact.model_dump(mode="json"))
            analysis = VideoAnalysis(
                id=analysis_id,
                video_asset_id=asset.id,
                status=VideoAnalysisStatus.COMPLETED,
                analysis_json_path=str(analysis_json_path),
                audio_path=str(extracted_audio_path) if extracted_audio_path else None,
                keyframes_dir=str(keyframes_dir),
            )
        except Exception as exc:
            self._write_json(
                analysis_json_path,
                {
                    "video_asset_id": asset.id,
                    "source_file_path": str(source_path),
                    "error": str(exc),
                    "created_at": datetime.now(UTC).isoformat(),
                },
            )
            analysis = VideoAnalysis(
                id=analysis_id,
                video_asset_id=asset.id,
                status=VideoAnalysisStatus.FAILED,
                analysis_json_path=str(analysis_json_path),
                error_message=str(exc),
            )

        self.db.add(analysis)
        self.db.commit()
        self.db.refresh(analysis)
        return analysis

    def _run_optional_step(
        self,
        step_name: str,
        operation: Callable[[], Path | None],
        warnings: list[str],
    ) -> Path | None:
        """Run an optional media-analysis step without failing the whole analysis.

        Args:
            step_name: Human-readable optional step name.
            operation: Zero-argument callable returning an optional artifact path.
            warnings: Warning list appended when the step fails.
        """
        try:
            result = operation()
        except Exception as exc:
            warnings.append(f"{step_name} skipped: {exc}")
            return None
        return result if isinstance(result, Path) else None

    def list_analyses(self, video_asset_id: str | None = None) -> list[VideoAnalysis]:
        """Return video analysis records, optionally filtered by asset ID.

        Args:
            video_asset_id: Optional video asset ID filter.
        """
        statement = select(VideoAnalysis).order_by(VideoAnalysis.created_at.desc())
        if video_asset_id is not None:
            statement = statement.where(VideoAnalysis.video_asset_id == video_asset_id)
        return list(self.db.scalars(statement).all())

    def get_analysis(self, analysis_id: str) -> VideoAnalysis | None:
        """Return a single video analysis by ID.

        Args:
            analysis_id: Unique analysis ID.
        """
        return self.db.get(VideoAnalysis, analysis_id)

    def _summarize_probe(self, probe_data: dict) -> dict[str, float | int | bool | None]:
        """Extract the small set of media fields needed by downstream modules."""
        streams = probe_data.get("streams", [])
        video_stream = next(
            (stream for stream in streams if stream.get("codec_type") == "video"),
            {},
        )
        has_audio = any(stream.get("codec_type") == "audio" for stream in streams)
        duration = probe_data.get("format", {}).get("duration") or video_stream.get("duration")
        frame_rate_text = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        return {
            "duration_seconds": float(duration) if duration is not None else None,
            "width": video_stream.get("width"),
            "height": video_stream.get("height"),
            "frame_rate": self._parse_frame_rate(frame_rate_text),
            "has_audio": has_audio,
        }

    def _parse_frame_rate(self, frame_rate_text: str | None) -> float | None:
        """Parse an ffprobe frame-rate fraction into a float."""
        if not frame_rate_text or frame_rate_text == "0/0":
            return None
        return float(Fraction(frame_rate_text))

    def _build_analysis_id(self, video_asset_id: str) -> str:
        """Build a stable readable analysis ID prefix for generated artifacts."""
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        return f"analysis-{video_asset_id[:8]}-{timestamp}"

    def _write_json(self, path: Path, payload: dict) -> None:
        """Write a JSON artifact with UTF-8 encoding."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
