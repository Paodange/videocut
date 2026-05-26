"""Packaged desktop-style startup entrypoint."""

from pathlib import Path

import uvicorn

from app.core.runtime import runtime_root

DEFAULT_CONFIG = """[server]
host = "127.0.0.1"
port = 8000

[paths]
storage_root = "storage"
frontend_dist_dir = "frontend_dist"

[database]
url = "sqlite:///videocut.db"

[tools]
ffmpeg_path = "tools/ffmpeg/bin/ffmpeg.exe"
ffprobe_path = "tools/ffmpeg/bin/ffprobe.exe"

[ai]
enable_transcription = false
enable_scene_detection = false
enable_visual_analysis = false
transcription_model = "small"

[llm]
enabled = false
api_key = ""
base_url = "https://api.openai.com/v1"
model = "gpt-4.1-mini"
timeout_seconds = 60
max_retries = 2
"""


def ensure_default_config() -> Path:
    """Create an exe-adjacent default config file when none exists.

    Returns:
        Path to the runtime configuration file.
    """
    config_path = runtime_root() / "config" / "app.toml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    if not config_path.exists():
        config_path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return config_path


def main() -> None:
    """Start the packaged VideoCut backend and frontend server."""
    ensure_default_config()
    from app.core.config import settings
    from app.main import app

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
