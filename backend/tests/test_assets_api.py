"""API tests for video asset endpoints."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    """Health endpoint should report that the API is available."""
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_and_read_video_asset(isolated_app: None) -> None:
    """Uploading a video should store the file and expose the asset through read APIs."""
    with TestClient(app) as client:
        upload_response = client.post(
            "/api/v1/assets?asset_type=published",
            files={"file": ("sample.mp4", b"fake-video-bytes", "video/mp4")},
        )
        assert upload_response.status_code == 201
        created_asset = upload_response.json()

        stored_path = Path(created_asset["file_path"])
        assert stored_path.exists()
        assert stored_path.read_bytes() == b"fake-video-bytes"
        assert created_asset["type"] == "published"
        assert created_asset["original_filename"] == "sample.mp4"
        assert created_asset["file_size"] == len(b"fake-video-bytes")

        list_response = client.get("/api/v1/assets")
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        detail_response = client.get(f"/api/v1/assets/{created_asset['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["id"] == created_asset["id"]
