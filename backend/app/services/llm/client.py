"""OpenAI-compatible LLM client."""

import base64
import json
import mimetypes
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings


class LlmError(RuntimeError):
    """Raised when an LLM request fails or returns invalid JSON."""


class OpenAICompatibleJsonClient:
    """Minimal OpenAI-compatible chat completions client for JSON outputs."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        """Create an OpenAI-compatible JSON client.

        Args:
            api_key: API key used for Bearer authentication.
            base_url: API base URL ending in `/v1` for OpenAI-compatible services.
            model: Chat model name.
            timeout_seconds: HTTP timeout in seconds.
            max_retries: Number of attempts for request or JSON parsing failures.
        """
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.model = model or settings.llm_model
        self.timeout_seconds = timeout_seconds or settings.llm_timeout_seconds
        self.max_retries = max_retries or settings.llm_max_retries

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Generate a JSON object with a chat completion model.

        Args:
            system_prompt: System instruction for the model.
            user_prompt: User content for the model.

        Raises:
            LlmError: Raised when configuration, request, or JSON parsing fails.
        """
        if not self.api_key:
            raise LlmError("LLM API key is not configured.")

        last_error: Exception | None = None
        for _ in range(max(self.max_retries, 1)):
            try:
                return self._request_json(system_prompt, user_prompt)
            except (httpx.HTTPError, json.JSONDecodeError, KeyError, LlmError) as exc:
                last_error = exc
        raise LlmError(f"LLM request failed: {last_error}") from last_error

    def generate_json_with_images(
        self,
        system_prompt: str,
        user_prompt: str,
        image_paths: list[Path],
    ) -> dict[str, Any]:
        """Generate a JSON object from text plus local images.

        Args:
            system_prompt: System instruction for the model.
            user_prompt: User content for the model.
            image_paths: Local image paths to send as base64 data URLs.

        Raises:
            LlmError: Raised when configuration, request, or JSON parsing fails.
        """
        if not self.api_key:
            raise LlmError("LLM API key is not configured.")

        content: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        for image_path in image_paths:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": self._image_data_url(image_path)},
                }
            )

        last_error: Exception | None = None
        for _ in range(max(self.max_retries, 1)):
            try:
                return self._request_json_from_messages(
                    [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": content},
                    ]
                )
            except (httpx.HTTPError, json.JSONDecodeError, KeyError, LlmError) as exc:
                last_error = exc
        raise LlmError(f"LLM vision request failed: {last_error}") from last_error

    def _request_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Perform one OpenAI-compatible chat completion request."""
        return self._request_json_from_messages(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

    def _request_json_from_messages(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """Perform one OpenAI-compatible chat completion request."""
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            },
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise LlmError("LLM response content is not text.")
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise LlmError("LLM response JSON is not an object.")
        return parsed

    def _image_data_url(self, image_path: Path) -> str:
        """Encode a local image as a data URL for OpenAI-compatible vision APIs."""
        mime_type = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
        data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        return f"data:{mime_type};base64,{data}"
