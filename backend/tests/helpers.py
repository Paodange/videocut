"""Test helper functions for building common MVP state."""

from fastapi.testclient import TestClient


def create_planned_edit_version(client: TestClient) -> dict:
    """Create and return one planned edit version through public APIs.

    Args:
        client: FastAPI test client.
    """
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
    return edit_response.json()["versions"][0]


def create_planned_edit_batch(client: TestClient) -> dict:
    """Create and return one style profile plus all planned edit versions.

    Args:
        client: FastAPI test client.
    """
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
    return {"style_profile_id": profile_id, "versions": edit_response.json()["versions"]}
