"""Runtime diagnostics API routes."""

from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.runtime import runtime_root
from app.schemas.runtime import LlmCheckResponse, RuntimeConfigResponse
from app.services.llm.client import LlmError, OpenAICompatibleJsonClient

router = APIRouter()


@router.get("/config", response_model=RuntimeConfigResponse)
def read_runtime_config() -> RuntimeConfigResponse:
    """Return safe configuration values loaded by the current backend process."""
    config_path = runtime_root() / "config" / "app.toml"
    return RuntimeConfigResponse(
        runtime_root=str(settings.runtime_root),
        config_path=str(config_path),
        storage_root=str(settings.storage_root),
        frontend_dist_dir=str(settings.frontend_dist_dir),
        database_url=settings.database_url,
        host=settings.host,
        port=settings.port,
        ffmpeg_path=settings.ffmpeg_path,
        ffprobe_path=settings.ffprobe_path,
        enable_transcription=settings.enable_transcription,
        enable_scene_detection=settings.enable_scene_detection,
        enable_visual_analysis=settings.enable_visual_analysis,
        transcription_model=settings.transcription_model,
        llm_enabled=settings.llm_enabled,
        llm_api_key_configured=bool(settings.llm_api_key),
        llm_base_url=settings.llm_base_url,
        llm_model=settings.llm_model,
        llm_timeout_seconds=settings.llm_timeout_seconds,
        llm_max_retries=settings.llm_max_retries,
    )


@router.post("/llm-check", response_model=LlmCheckResponse)
def check_llm_connectivity() -> LlmCheckResponse:
    """Call the configured LLM once and return a small JSON result."""
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LLM is disabled in the current backend process.",
        )
    try:
        response = OpenAICompatibleJsonClient().generate_json(
            system_prompt=(
                "You are a diagnostics endpoint. Return only a JSON object and no markdown."
            ),
            user_prompt=(
                'Return exactly this JSON object: {"ok": true, '
                '"purpose": "videocut_llm_check"}'
            ),
        )
    except LlmError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM check failed: {exc}",
        ) from exc
    return LlmCheckResponse(
        ok=True,
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        response=response,
    )
