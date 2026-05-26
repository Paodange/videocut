"""API tests for runtime diagnostics endpoints."""

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_runtime_config_masks_api_key() -> None:
    """Runtime config should expose useful flags without returning secrets."""
    original_api_key = settings.llm_api_key
    settings.llm_api_key = "secret-value"
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/runtime/config")
    finally:
        settings.llm_api_key = original_api_key

    assert response.status_code == 200
    payload = response.json()
    assert payload["llm_api_key_configured"] is True
    assert "llm_api_key" not in payload
    assert "secret-value" not in response.text


def test_llm_check_requires_enabled_llm() -> None:
    """LLM check should report disabled LLM before attempting an external call."""
    original_enabled = settings.llm_enabled
    settings.llm_enabled = False
    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/runtime/llm-check")
    finally:
        settings.llm_enabled = original_enabled

    assert response.status_code == 400
    assert response.json()["detail"] == "LLM is disabled in the current backend process."
