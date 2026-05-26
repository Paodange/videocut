"""API tests for video analysis endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from tests.fakes import FakeExtractor, FakeInspector, FakeTranscriber, FakeVisionAnalyzer


def test_analyze_published_video(monkeypatch, isolated_app: None) -> None:
    """Analyzing a published video should create a completed analysis artifact."""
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
                transcriber=FakeTranscriber(),
                visual_analyzer=FakeVisionAnalyzer(),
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
        created_analysis = analysis_response.json()
        assert created_analysis["status"] == "completed"
        assert created_analysis["video_asset_id"] == asset_id

        analysis_path = Path(created_analysis["analysis_json_path"])
        artifact = json.loads(analysis_path.read_text(encoding="utf-8"))
        assert artifact["duration_seconds"] == 12.5
        assert artifact["width"] == 1080
        assert artifact["height"] == 1920
        assert artifact["frame_rate"] == 30.0
        assert Path(artifact["transcript_json_path"]).exists()
        assert Path(artifact["visual_analysis_json_path"]).exists()
        assert Path(created_analysis["audio_path"]).exists()
        assert Path(created_analysis["keyframes_dir"]).exists()

        list_response = client.get(f"/api/v1/analysis?video_asset_id={asset_id}")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        detail_response = client.get(f"/api/v1/analysis/{created_analysis['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["id"] == created_analysis["id"]
