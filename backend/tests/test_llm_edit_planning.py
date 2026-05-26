"""Tests for LLM-assisted edit planning."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from app.services.llm.client import LlmError
from tests.fakes import FakeExtractor, FakeInspector
from tests.helpers import create_planned_edit_batch


class FakeLlmClient:
    """LLM client test double returning valid plans."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Return three valid edit plans.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing candidate clips.
        """
        clips = json.loads(user_prompt)["candidate_clips"]
        first_clip = clips[0]
        return {
            "edit_plans": [
                {
                    "strategy": f"llm_strategy_{index}",
                    "label": f"LLM Strategy {index}",
                    "target_duration": first_clip["end_time"] - first_clip["start_time"],
                    "hook_text": "LLM hook",
                    "clip_sequence": [
                        {
                            "clip_id": first_clip["clip_id"],
                            "start_time": first_clip["start_time"],
                            "end_time": first_clip["end_time"],
                            "recommended_usage": first_clip["recommended_usage"],
                        }
                    ],
                    "subtitle_style": "LLM subtitle",
                    "bgm_style": "LLM music",
                    "transition_style": "LLM cut",
                    "cover_text": "LLM cover",
                    "title_suggestion": "LLM title",
                    "reasoning_summary": "LLM reason",
                }
                for index in range(3)
            ]
        }


class FailingLlmClient:
    """LLM client test double raising an error."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Raise an LLM error.

        Args:
            system_prompt: System prompt.
            user_prompt: User prompt containing candidate clips.
        """
        raise LlmError("boom")


def configure_media_fakes(monkeypatch) -> None:
    """Configure fake video analysis and raw clip analysis services.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
    """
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
    monkeypatch.setattr(
        "app.api.v1.clips.RawClipAnalysisService",
        lambda db, storage_manager: RawClipAnalysisService(
            db=db,
            storage_manager=storage_manager,
            inspector=FakeInspector(),
            segment_seconds=8,
        ),
    )


def test_llm_edit_planning_success(monkeypatch, isolated_app: None) -> None:
    """When LLM planning succeeds, generated edit plans should be marked as LLM output."""
    configure_media_fakes(monkeypatch)
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True
    monkeypatch.setattr(
        "app.api.v1.edit_versions.EditPlanningService",
        lambda db, storage_manager: __import__(
            "app.services.edit_planning",
            fromlist=["EditPlanningService"],
        ).EditPlanningService(
            db=db,
            storage_manager=storage_manager,
            llm_client=FakeLlmClient(),
        ),
    )

    try:
        with TestClient(app) as client:
            batch = create_planned_edit_batch(client)
            plan_path = Path(batch["versions"][0]["edit_plan_json_path"])
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            assert plan["generated_by"] == "llm"
            assert plan["hook_text"] == "LLM hook"
    finally:
        settings.llm_enabled = original_enabled


def test_llm_edit_planning_fallback(monkeypatch, isolated_app: None) -> None:
    """When LLM planning fails, edit planning should fall back to rule-based plans."""
    configure_media_fakes(monkeypatch)
    original_enabled = settings.llm_enabled
    settings.llm_enabled = True
    monkeypatch.setattr(
        "app.api.v1.edit_versions.EditPlanningService",
        lambda db, storage_manager: __import__(
            "app.services.edit_planning",
            fromlist=["EditPlanningService"],
        ).EditPlanningService(
            db=db,
            storage_manager=storage_manager,
            llm_client=FailingLlmClient(),
        ),
    )

    try:
        with TestClient(app) as client:
            batch = create_planned_edit_batch(client)
            plan_path = Path(batch["versions"][0]["edit_plan_json_path"])
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            assert plan["strategy"] == "hook_first"
            assert "generated_by" not in plan
    finally:
        settings.llm_enabled = original_enabled
