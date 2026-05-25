"""API tests for generated artifact downloads."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from app.services.rendering import EditRenderingService
from tests.fakes import FakeExtractor, FakeInspector, FakeRenderer
from tests.helpers import create_planned_edit_batch


def test_download_generated_artifacts(monkeypatch, isolated_app: None) -> None:
    """Generated files should be downloadable through business-object APIs."""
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
    monkeypatch.setattr(
        "app.api.v1.edit_versions.EditRenderingService",
        lambda db, storage_manager: EditRenderingService(
            db=db,
            storage_manager=storage_manager,
            renderer=FakeRenderer(),
        ),
    )

    with TestClient(app) as client:
        batch = create_planned_edit_batch(client)
        published_asset = client.get("/api/v1/assets?asset_type=published").json()[0]
        raw_asset = client.get("/api/v1/assets?asset_type=raw").json()[0]
        analysis = client.get(
            f"/api/v1/analysis?video_asset_id={published_asset['id']}"
        ).json()[0]
        version = batch["versions"][0]

        asset_download = client.get(f"/api/v1/assets/{published_asset['id']}/download")
        assert asset_download.status_code == 200
        assert asset_download.content == b"fake-video-bytes"

        analysis_download = client.get(f"/api/v1/analysis/{analysis['id']}/artifact")
        assert analysis_download.status_code == 200
        assert json.loads(analysis_download.content)["video_asset_id"] == published_asset["id"]

        keyframes_download = client.get(f"/api/v1/analysis/{analysis['id']}/keyframes")
        assert keyframes_download.status_code == 200
        assert keyframes_download.content.startswith(b"PK")

        profile_download = client.get(
            f"/api/v1/style-profiles/{batch['style_profile_id']}/download"
        )
        assert profile_download.status_code == 200
        assert json.loads(profile_download.content)["video_count"] == 1

        plan_download = client.get(f"/api/v1/edit-versions/{version['id']}/plan")
        assert plan_download.status_code == 200
        assert json.loads(plan_download.content)["raw_video_asset_id"] == raw_asset["id"]

        rendered_response = client.post(f"/api/v1/edit-versions/{version['id']}/render")
        rendered_path = Path(rendered_response.json()["output_file_path"])
        assert rendered_path.exists()
        rendered_download = client.get(f"/api/v1/edit-versions/{version['id']}/download")
        assert rendered_download.status_code == 200
        assert rendered_download.content == b"fake-rendered-video"

        csv_content = (
            "video_id,version_id,publish_time,views,likes,comments,shares,"
            "avg_watch_duration,completion_rate\n"
            f"douyin-1,{version['id']},2026-05-25 10:00:00,1000,100,20,10,8.5,0.42\n"
        )
        client.post(
            "/api/v1/performance/import",
            files={"file": ("performance.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        report = client.post(
            "/api/v1/optimization-reports",
            json={"style_profile_id": batch["style_profile_id"]},
        ).json()
        report_download = client.get(f"/api/v1/optimization-reports/{report['id']}/download")
        assert report_download.status_code == 200
        assert json.loads(report_download.content)["record_count"] == 1

