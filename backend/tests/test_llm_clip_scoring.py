"""Tests for LLM-assisted raw clip scoring."""

import json

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from app.services.llm.client import LlmError
from tests.fakes import FakeInspector


class FakeClipScoringLlmClient:
    """LLM client test double returning valid clip assessments."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Return clip assessments for every candidate clip.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing candidate clips.
        """
        clips = json.loads(user_prompt)["candidate_clips"]
        return {
            "assessments": [
                {
                    "clip_id": clip["clip_id"],
                    "scores": {
                        "usable_score": 0.91,
                        "hook_potential_score": 0.88 if index == 0 else 0.35,
                        "clarity_score": 0.82,
                        "speaker_energy_score": 0.77,
                        "information_density_score": 0.74,
                        "topic_relevance_score": 0.81,
                        "novelty_score": 0.66,
                        "trust_score": 0.8,
                        "cta_potential_score": 0.2,
                        "risk_score": 0.1,
                    },
                    "recommended_usage": "opening_candidate" if index == 0 else "body_candidate",
                    "topic_tags": ["避坑", "购买决策"],
                    "selling_points": ["卖点"],
                    "pain_points": ["痛点"],
                    "key_quotes": ["买之前先看这个坑"],
                    "problems": [],
                    "reason": "表达清楚，适合剪辑。",
                }
                for index, clip in enumerate(clips)
            ]
        }


class FailingClipScoringLlmClient:
    """LLM client test double raising an error."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Raise an LLM error.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing candidate clips.
        """
        raise LlmError("clip scoring boom")


def test_llm_clip_scoring_success(monkeypatch, isolated_app: None) -> None:
    """When LLM clip scoring succeeds, raw clip scores should include LLM fields."""
    _patch_clip_service(monkeypatch, FakeClipScoringLlmClient())
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True

    try:
        with TestClient(app) as client:
            asset_id = _create_raw_asset(client)
            response = client.post(f"/api/v1/clips/raw/{asset_id}")
            assert response.status_code == 200
            first_segment = response.json()["segments"][0]
            scores = json.loads(first_segment["scores_json"])
            tags = json.loads(first_segment["tags_json"])
            assert scores["usable_score"] == 0.91
            assert scores["source"] == "llm"
            assert scores["hook_potential_score"] == 0.88
            assert scores["key_quotes"] == ["买之前先看这个坑"]
            assert tags == ["避坑", "购买决策"]
            assert first_segment["recommended_usage"] == "opening_candidate"
    finally:
        settings.llm_enabled = original_enabled


def test_llm_clip_scoring_fallback(monkeypatch, isolated_app: None) -> None:
    """When LLM clip scoring fails, rule-based scores should remain available."""
    _patch_clip_service(monkeypatch, FailingClipScoringLlmClient())
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True

    try:
        with TestClient(app) as client:
            asset_id = _create_raw_asset(client)
            response = client.post(f"/api/v1/clips/raw/{asset_id}")
            assert response.status_code == 200
            first_segment = response.json()["segments"][0]
            scores = json.loads(first_segment["scores_json"])
            assert scores["hook_potential_score"] == 0.75
            assert first_segment["recommended_usage"] == "opening_candidate"
    finally:
        settings.llm_enabled = original_enabled


def _patch_clip_service(monkeypatch, llm_client: object) -> None:
    """Patch raw clip analysis service with a fake LLM client.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
        llm_client: Fake LLM client implementation.
    """
    monkeypatch.setattr(
        "app.api.v1.clips.RawClipAnalysisService",
        lambda db, storage_manager: RawClipAnalysisService(
            db=db,
            storage_manager=storage_manager,
            inspector=FakeInspector(),
            llm_client=llm_client,
            segment_seconds=8,
        ),
    )


def _create_raw_asset(client: TestClient) -> str:
    """Create a raw video asset through the public API.

    Args:
        client: FastAPI test client.
    """
    upload_response = client.post(
        "/api/v1/assets?asset_type=raw",
        files={"file": ("raw.mp4", b"fake-video-bytes", "video/mp4")},
    )
    return upload_response.json()["id"]
