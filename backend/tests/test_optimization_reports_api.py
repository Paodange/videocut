"""API tests for optimization report endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from tests.fakes import FakeExtractor, FakeInspector
from tests.helpers import create_planned_edit_batch


def test_create_optimization_report(monkeypatch, isolated_app: None) -> None:
    """Optimization reports should summarize imported performance data."""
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

    with TestClient(app) as client:
        batch = create_planned_edit_batch(client)
        first_version_id = batch["versions"][0]["id"]
        csv_content = (
            "video_id,version_id,publish_time,views,likes,comments,shares,"
            "avg_watch_duration,completion_rate\n"
            f"douyin-1,{first_version_id},2026-05-25 10:00:00,1000,100,20,10,8.5,0.42\n"
        )
        client.post(
            "/api/v1/performance/import",
            files={"file": ("performance.csv", csv_content.encode("utf-8"), "text/csv")},
        )

        report_response = client.post(
            "/api/v1/optimization-reports",
            json={"style_profile_id": batch["style_profile_id"]},
        )
        assert report_response.status_code == 201
        report = report_response.json()
        artifact = json.loads(Path(report["recommendations_json_path"]).read_text("utf-8"))
        assert artifact["record_count"] == 1
        assert artifact["averages"]["like_rate"] == 0.1
        assert artifact["recommendations"]["continue_using"]
        assert artifact["recommendations"]["next_tests"]

        list_response = client.get(
            f"/api/v1/optimization-reports?style_profile_id={batch['style_profile_id']}"
        )
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        detail_response = client.get(f"/api/v1/optimization-reports/{report['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["id"] == report["id"]

