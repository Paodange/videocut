"""Application configuration."""

from functools import cached_property
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.external_config import config_value, load_external_config, resolve_config_path
from app.core.runtime import backend_root
from app.core.runtime import runtime_root as get_runtime_root

external_config = load_external_config()


def resolve_database_url(value: str) -> str:
    """Resolve relative SQLite URLs against the runtime root.

    Args:
        value: Database URL from config or defaults.
    """
    prefix = "sqlite:///"
    if not value.startswith(prefix):
        return value
    sqlite_path = Path(value.removeprefix(prefix))
    if sqlite_path.is_absolute():
        return value
    return f"{prefix}{get_runtime_root() / sqlite_path}"


class Settings(BaseSettings):
    """Runtime settings for the backend service.

    Attributes:
        app_name: Human-readable API name.
        app_version: API version displayed in OpenAPI metadata.
        api_prefix: Prefix applied to all API routes.
        project_root: Absolute backend project root.
        storage_root: Directory used for uploaded and derived media files.
        database_url: SQLAlchemy database URL.
        host: API host used by packaged startup.
        port: API port used by packaged startup.
        frontend_dist_dir: Directory containing built frontend files.
        ffmpeg_path: FFmpeg executable path or command name.
        ffprobe_path: ffprobe executable path or command name.
        transcription_model: faster-whisper model name or local model path.
        enable_transcription: Whether to run transcription during video analysis.
        enable_scene_detection: Whether to run PySceneDetect during video analysis.
        enable_visual_analysis: Whether to run LLM keyframe visual analysis.
        llm_enabled: Whether LLM-assisted planning is enabled.
        llm_api_key: OpenAI-compatible API key.
        llm_base_url: OpenAI-compatible API base URL.
        llm_model: Model used for JSON planning.
        llm_timeout_seconds: HTTP request timeout for LLM calls.
        llm_max_retries: Number of retries for malformed or failed LLM calls.
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="VIDEOCUT_")

    app_name: str = "VideoCut Backend"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    host: str = config_value(external_config, "server", "host", "127.0.0.1")
    port: int = int(config_value(external_config, "server", "port", 8000))
    project_root: Path = backend_root()
    runtime_root: Path = get_runtime_root()
    storage_root: Path = resolve_config_path(
        config_value(external_config, "paths", "storage_root", "storage")
    )
    frontend_dist_dir: Path = resolve_config_path(
        config_value(external_config, "paths", "frontend_dist_dir", "frontend_dist")
    )
    database_url: str = resolve_database_url(
        config_value(
            external_config,
            "database",
            "url",
            f"sqlite:///{get_runtime_root() / 'videocut.db'}",
        )
    )
    ffmpeg_path: str = str(
        resolve_config_path(config_value(external_config, "tools", "ffmpeg_path", "ffmpeg"))
        if config_value(external_config, "tools", "ffmpeg_path", "ffmpeg") != "ffmpeg"
        else "ffmpeg"
    )
    ffprobe_path: str = str(
        resolve_config_path(config_value(external_config, "tools", "ffprobe_path", "ffprobe"))
        if config_value(external_config, "tools", "ffprobe_path", "ffprobe") != "ffprobe"
        else "ffprobe"
    )
    transcription_model: str = config_value(
        external_config,
        "ai",
        "transcription_model",
        "small",
    )
    enable_transcription: bool = bool(
        config_value(external_config, "ai", "enable_transcription", False)
    )
    enable_scene_detection: bool = bool(
        config_value(external_config, "ai", "enable_scene_detection", False)
    )
    enable_visual_analysis: bool = bool(
        config_value(external_config, "ai", "enable_visual_analysis", False)
    )
    llm_enabled: bool = bool(config_value(external_config, "llm", "enabled", False))
    llm_api_key: str = config_value(external_config, "llm", "api_key", "")
    llm_base_url: str = config_value(
        external_config,
        "llm",
        "base_url",
        "https://api.openai.com/v1",
    )
    llm_model: str = config_value(external_config, "llm", "model", "gpt-4.1-mini")
    llm_timeout_seconds: int = int(config_value(external_config, "llm", "timeout_seconds", 60))
    llm_max_retries: int = int(config_value(external_config, "llm", "max_retries", 2))

    @cached_property
    def allowed_video_extensions(self) -> set[str]:
        """Return file extensions accepted by the upload endpoint."""
        return {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}


settings = Settings()
