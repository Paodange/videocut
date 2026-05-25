"""API tests for style profile endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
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

