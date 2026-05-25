"""API tests for raw clip analysis endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from tests.fakes import FakeInspector


def test_analyze_raw_video(monkeypatch, isolated_app: None) -> None:
    """Analyzing raw footage should create fixed-window clip segments."""
    monkeypatch.setattr(
        "app.api.v1.clips.RawClipAnalysisService",
        lambda db, storage_manager: RawClipAnalysisService(
            db=db,
            storage_manager=storage_manager,
            inspector=FakeInspector(),
            segment_seconds=8,
        ),
    )

    with TestClient(app) as client:
        upload_response = client.post(
            "/api/v1/assets?asset_type=raw",
            files={"file": ("raw.mp4", b"fake-video-bytes", "video/mp4")},
        )
        asset_id = upload_response.json()["id"]

        clip_response = client.post(f"/api/v1/clips/raw/{asset_id}")
        assert clip_response.status_code == 200
        inventory = clip_response.json()
        assert inventory["video_asset_id"] == asset_id
        assert len(inventory["segments"]) == 2
        assert inventory["segments"][0]["recommended_usage"] == "opening_candidate"
        assert inventory["segments"][1]["recommended_usage"] == "body_candidate"

        inventory_path = Path(inventory["inventory_json_path"])
        artifact = json.loads(inventory_path.read_text(encoding="utf-8"))
        assert artifact["segment_count"] == 2
        assert artifact["segments"][0]["tags"] == ["candidate_hook", "raw_segment"]

        list_response = client.get(f"/api/v1/clips?video_asset_id={asset_id}")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 2

