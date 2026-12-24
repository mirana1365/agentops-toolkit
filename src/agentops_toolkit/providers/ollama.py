"""Local Ollama chat provider."""

from __future__ import annotations

import time
from typing import Any

from agentops_toolkit.core.errors import ProviderError
from agentops_toolkit.core.models import ProviderRequest, ProviderResponse, TokenUsage
from agentops_toolkit.providers.base import BaseProvider
from agentops_toolkit.providers.http import HttpTransport, post_json, validate_http_url


class OllamaProvider(BaseProvider):
    """Adapter for Ollama's `/api/chat` HTTP endpoint."""

    def __init__(
        self,
        *,
        name: str = "ollama",
        model: str = "llama3.2",
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 60.0,
        transport: HttpTransport | None = None,
    ) -> None:
        super().__init__(name=name, default_model=model)
        self.base_url = validate_http_url(base_url.rstrip("/"))
        self.timeout_seconds = timeout_seconds
        self._transport = post_json if transport is None else transport

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        model = self.resolve_model(request)
        url = f"{self.base_url}/api/chat"
        options: dict[str, Any] = {"temperature": request.temperature}
        if request.max_tokens is not None:
            options["num_predict"] = request.max_tokens

        payload: dict[str, Any] = {
            "model": model,
            "messages": [msg.to_dict() for msg in request.messages],
            "stream": False,
            "options": options,
        }

        start = time.perf_counter()
        raw = self._transport(url, payload, {}, self.timeout_seconds)
        latency_ms = (time.perf_counter() - start) * 1000.0

        message = raw.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ProviderError("Ollama response missing string 'message.content'")

        prompt_tokens = int(raw.get("prompt_eval_count", 0))
        completion_tokens = int(raw.get("eval_count", 0))

        return ProviderResponse(
            content=message["content"],
            model=str(raw.get("model", model)),
            provider=self.name,
            usage=TokenUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
            latency_ms=latency_ms,
            raw=raw,
        )
