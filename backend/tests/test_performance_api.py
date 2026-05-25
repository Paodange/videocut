"""API tests for performance data import endpoints."""

from fastapi.testclient import TestClient

from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from tests.fakes import FakeExtractor, FakeInspector
from tests.helpers import create_planned_edit_version


def test_import_performance_csv(monkeypatch, isolated_app: None) -> None:
    """Importing a CSV file should create performance records for edit versions."""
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
        version = create_planned_edit_version(client)
        csv_content = (
            "video_id,version_id,publish_time,views,likes,comments,shares,"
            "avg_watch_duration,completion_rate\n"
            f"douyin-1,{version['id']},2026-05-25 10:00:00,1000,100,20,10,8.5,0.42\n"
        )

        import_response = client.post(
            "/api/v1/performance/import",
            files={"file": ("performance.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        assert import_response.status_code == 200
        payload = import_response.json()
        assert payload["imported_count"] == 1
        assert payload["records"][0]["platform_video_id"] == "douyin-1"
        assert payload["records"][0]["views"] == 1000
        assert payload["records"][0]["completion_rate"] == 0.42

        list_response = client.get(f"/api/v1/performance?edit_version_id={version['id']}")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

