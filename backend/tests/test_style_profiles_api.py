"""API tests for style profile endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.llm.client import LlmError
from app.services.style_profiles import StyleProfileService
from tests.fakes import FakeExtractor, FakeInspector


def test_create_style_profile(monkeypatch, isolated_app: None) -> None:
    """Creating a style profile should aggregate completed video analysis artifacts."""
    monkeypatch.setattr(
        "app.api.v1.analysis.PublishedVideoAnalysisService",
        lambda db, storage_manager: __import__(
            "app.services.video_analysis",
            fromlist=["PublishedVideoAnalysisService"],
        ).PublishedVideoAnalysisService(
            db=db,
            storage_manager=storage_manager,
            inspector=FakeInspector(),
            extractor=FakeExtractor(),
        ),
    )

    with TestClient(app) as client:
        upload_response = client.post(
            "/api/v1/assets?asset_type=published",
            files={"file": ("sample.mp4", b"fake-video-bytes", "video/mp4")},
        )
        asset_id = upload_response.json()["id"]
        analysis_response = client.post(f"/api/v1/analysis/published/{asset_id}")
        assert analysis_response.status_code == 201

        profile_response = client.post(
            "/api/v1/style-profiles",
            json={"video_asset_ids": [asset_id]},
        )
        assert profile_response.status_code == 201
        profile = profile_response.json()

        profile_path = Path(profile["profile_json_path"])
        artifact = json.loads(profile_path.read_text(encoding="utf-8"))
        assert artifact["source_video_ids"] == [asset_id]
        assert artifact["video_count"] == 1
        assert artifact["average_duration_seconds"] == 12.5
        assert artifact["common_aspect_ratio"] == "9:16"
        assert artifact["average_frame_rate"] == 30.0
        assert artifact["audio_presence_rate"] == 1.0
        assert artifact["average_keyframe_count"] == 1.0
        assert artifact["editing_notes"]

        list_response = client.get("/api/v1/style-profiles")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        detail_response = client.get(f"/api/v1/style-profiles/{profile['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["id"] == profile["id"]


class FakeStyleProfileLlmClient:
    """LLM client test double returning a valid style profile."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Return a valid LLM style profile payload.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing historical video artifacts.
        """
        return {
            "opening_hook_types": ["痛点开头", "反常识开头"],
            "pacing": "前三秒高密度，之后硬切推进。",
            "subtitle_style": {
                "position": "bottom",
                "density": "high",
                "tone": "短句强调",
            },
            "visual_style_notes": ["近景口播", "硬切", "重点词强调"],
            "cta_patterns": ["评论区引导"],
            "content_structure": ["hook", "problem", "solution", "cta"],
            "editing_rules": ["开头 3 秒必须抛出具体冲突。"],
            "title_style": "直接承诺收益",
            "confidence": 0.82,
        }


class FailingStyleProfileLlmClient:
    """LLM client test double raising an error."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Raise an LLM error.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing historical video artifacts.
        """
        raise LlmError("style profile boom")


def test_create_llm_style_profile(monkeypatch, isolated_app: None) -> None:
    """When LLM is enabled, style profile generation should use LLM output."""
    _patch_analysis_service(monkeypatch)
    _patch_style_profile_service(monkeypatch, FakeStyleProfileLlmClient())
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True

    try:
        with TestClient(app) as client:
            asset_id = _create_analyzed_published_asset(client)
            profile_response = client.post(
                "/api/v1/style-profiles",
                json={"video_asset_ids": [asset_id]},
            )
            assert profile_response.status_code == 201
            profile = profile_response.json()
            artifact = json.loads(Path(profile["profile_json_path"]).read_text("utf-8"))
            assert artifact["generated_by"] == "llm"
            assert artifact["llm_profile"]["opening_hook_types"] == ["痛点开头", "反常识开头"]
            assert artifact["llm_profile"]["confidence"] == 0.82
    finally:
        settings.llm_enabled = original_enabled


def test_create_style_profile_falls_back_when_llm_fails(
    monkeypatch,
    isolated_app: None,
) -> None:
    """When LLM profiling fails, style profile generation should use rule fallback."""
    _patch_analysis_service(monkeypatch)
    _patch_style_profile_service(monkeypatch, FailingStyleProfileLlmClient())
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True

    try:
        with TestClient(app) as client:
            asset_id = _create_analyzed_published_asset(client)
            profile_response = client.post(
                "/api/v1/style-profiles",
                json={"video_asset_ids": [asset_id]},
            )
            assert profile_response.status_code == 201
            profile = profile_response.json()
            artifact = json.loads(Path(profile["profile_json_path"]).read_text("utf-8"))
            assert "generated_by" not in artifact
            assert artifact["average_duration_seconds"] == 12.5
    finally:
        settings.llm_enabled = original_enabled


def _patch_analysis_service(monkeypatch) -> None:
    """Patch published video analysis to avoid invoking FFmpeg in tests."""
    monkeypatch.setattr(
        "app.api.v1.analysis.PublishedVideoAnalysisService",
        lambda db, storage_manager: __import__(
            "app.services.video_analysis",
            fromlist=["PublishedVideoAnalysisService"],
        ).PublishedVideoAnalysisService(
            db=db,
            storage_manager=storage_manager,
            inspector=FakeInspector(),
            extractor=FakeExtractor(),
        ),
    )


def _patch_style_profile_service(monkeypatch, llm_client: object) -> None:
    """Patch style profile service with a fake LLM client.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
        llm_client: Fake LLM client implementation.
    """
    monkeypatch.setattr(
        "app.api.v1.style_profiles.StyleProfileService",
        lambda db, storage_manager: StyleProfileService(
            db=db,
            storage_manager=storage_manager,
            llm_client=llm_client,
        ),
    )


def _create_analyzed_published_asset(client: TestClient) -> str:
    """Create a published asset and completed analysis through public APIs.

    Args:
        client: FastAPI test client.
    """
    upload_response = client.post(
        "/api/v1/assets?asset_type=published",
        files={"file": ("sample.mp4", b"fake-video-bytes", "video/mp4")},
    )
    asset_id = upload_response.json()["id"]
    analysis_response = client.post(f"/api/v1/analysis/published/{asset_id}")
    assert analysis_response.status_code == 201
    return asset_id
