from __future__ import annotations

import os
from typing import Any

import requests

from providers.base import ModelResponse, ToolCall


class OllamaProvider:
    """Local Ollama chat provider with normalized tool_calls output."""

    def __init__(
        self,
        *,
        base_url_env: str = "OLLAMA_BASE_URL",
        model_env: str = "OLLAMA_MODEL",
        default_base_url: str = "http://localhost:11434",
        default_model: str = "llama3.1",
    ) -> None:
        self.base_url_env = base_url_env
        self.model_env = model_env
        self.base_url = os.getenv(base_url_env, default_base_url).rstrip("/")
        self.default_model = os.getenv(model_env, default_model)

    def complete(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.0,
        tool_choice: Any | None = None,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if tools:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        try:
            resp = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=120)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Ollama request failed. Is Ollama running at {self.base_url}, "
                f"and is model {payload['model']!r} pulled?"
            ) from exc

        data = resp.json()
        message = data.get("message") or {}
        calls: list[ToolCall] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            name = function.get("name")
            args = function.get("arguments") or {}
            if name:
                calls.append(ToolCall(name=name, args=args))

        return ModelResponse(text=message.get("content"), tool_calls=calls, raw=data)
