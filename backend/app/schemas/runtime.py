"""Runtime diagnostics API schemas."""

from pydantic import BaseModel, Field


class RuntimeConfigResponse(BaseModel):
    """Safe runtime configuration values exposed for local diagnostics."""

    runtime_root: str = Field(description="Directory used as the runtime root.")
    config_path: str = Field(description="Path to the TOML configuration file.")
    storage_root: str = Field(description="Directory used for local media storage.")
    frontend_dist_dir: str = Field(description="Directory used for built frontend assets.")
    database_url: str = Field(description="Database URL with no credentials.")
    host: str = Field(description="Configured backend host.")
    port: int = Field(description="Configured backend port.")
    ffmpeg_path: str = Field(description="Configured FFmpeg executable path.")
    ffprobe_path: str = Field(description="Configured ffprobe executable path.")
    enable_transcription: bool = Field(description="Whether transcription is enabled.")
    enable_scene_detection: bool = Field(description="Whether scene detection is enabled.")
    enable_visual_analysis: bool = Field(description="Whether LLM keyframe analysis is enabled.")
    transcription_model: str = Field(description="Configured transcription model.")
    llm_enabled: bool = Field(description="Whether LLM features are enabled.")
    llm_api_key_configured: bool = Field(description="Whether an LLM API key is configured.")
    llm_base_url: str = Field(description="Configured OpenAI-compatible base URL.")
    llm_model: str = Field(description="Configured LLM model.")
    llm_timeout_seconds: int = Field(description="Configured LLM request timeout.")
    llm_max_retries: int = Field(description="Configured LLM retry count.")


class LlmCheckResponse(BaseModel):
    """Result returned by the LLM connectivity check endpoint."""

    ok: bool = Field(description="Whether the LLM check completed successfully.")
    model: str = Field(description="Model used by the check.")
    base_url: str = Field(description="Base URL used by the check.")
    response: dict[str, object] = Field(description="Parsed JSON response from the model.")
