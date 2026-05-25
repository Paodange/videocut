"""API tests for edit planning endpoints."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.clip_analysis import RawClipAnalysisService
from app.services.rendering import EditRenderingService
from tests.fakes import FakeExtractor, FakeInspector, FakeRenderer


def test_create_edit_versions(monkeypatch, isolated_app: None) -> None:
    """Creating edit versions should generate three structured edit plan artifacts."""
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
        published_response = client.post(
            "/api/v1/assets?asset_type=published",
            files={"file": ("published.mp4", b"fake-video-bytes", "video/mp4")},
        )
        published_id = published_response.json()["id"]
        client.post(f"/api/v1/analysis/published/{published_id}")
        profile_response = client.post(
            "/api/v1/style-profiles",
            json={"video_asset_ids": [published_id]},
        )
        profile_id = profile_response.json()["id"]

        raw_response = client.post(
            "/api/v1/assets?asset_type=raw",
            files={"file": ("raw.mp4", b"fake-video-bytes", "video/mp4")},
        )
        raw_id = raw_response.json()["id"]
        client.post(f"/api/v1/clips/raw/{raw_id}")

        edit_response = client.post(
            "/api/v1/edit-versions",
            json={
                "style_profile_id": profile_id,
                "raw_video_asset_id": raw_id,
                "goal": "带货",
            },
        )
        assert edit_response.status_code == 201
        versions = edit_response.json()["versions"]
        assert len(versions) == 3

        first_plan = json.loads(Path(versions[0]["edit_plan_json_path"]).read_text("utf-8"))
        assert first_plan["goal"] == "带货"
        assert first_plan["strategy"] == "hook_first"
        assert first_plan["clip_sequence"]
        assert first_plan["subtitle_style"]

        list_response = client.get(f"/api/v1/edit-versions?style_profile_id={profile_id}")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 3

        detail_response = client.get(f"/api/v1/edit-versions/{versions[0]['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["id"] == versions[0]["id"]


def test_render_edit_version(monkeypatch, isolated_app: None) -> None:
    """Rendering an edit version should mark it rendered and attach an output file."""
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
        published_response = client.post(
            "/api/v1/assets?asset_type=published",
            files={"file": ("published.mp4", b"fake-video-bytes", "video/mp4")},
        )
        published_id = published_response.json()["id"]
        client.post(f"/api/v1/analysis/published/{published_id}")
        profile_response = client.post(
            "/api/v1/style-profiles",
            json={"video_asset_ids": [published_id]},
        )
        profile_id = profile_response.json()["id"]

        raw_response = client.post(
            "/api/v1/assets?asset_type=raw",
            files={"file": ("raw.mp4", b"fake-video-bytes", "video/mp4")},
        )
        raw_id = raw_response.json()["id"]
        client.post(f"/api/v1/clips/raw/{raw_id}")
        edit_response = client.post(
            "/api/v1/edit-versions",
            json={
                "style_profile_id": profile_id,
                "raw_video_asset_id": raw_id,
                "goal": "带货",
            },
        )
        version_id = edit_response.json()["versions"][0]["id"]

        render_response = client.post(f"/api/v1/edit-versions/{version_id}/render")
        assert render_response.status_code == 200
        rendered_version = render_response.json()
        assert rendered_version["status"] == "rendered"
        assert Path(rendered_version["output_file_path"]).read_bytes() == b"fake-rendered-video"
