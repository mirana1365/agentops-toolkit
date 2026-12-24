"""OpenAI-compatible `/chat/completions` provider."""

from __future__ import annotations

import os
import time
from typing import Any

from agentops_toolkit.core.errors import ProviderError
from agentops_toolkit.core.models import ProviderRequest, ProviderResponse, TokenUsage
from agentops_toolkit.providers.base import BaseProvider
from agentops_toolkit.providers.http import HttpTransport, post_json, validate_http_url


class OpenAICompatibleProvider(BaseProvider):
    """Adapter for OpenAI and compatible chat-completions APIs."""

    def __init__(
        self,
        *,
        name: str = "openai",
        model: str = "gpt-4o-mini",
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 30.0,
        extra_headers: dict[str, str] | None = None,
        transport: HttpTransport | None = None,
    ) -> None:
        super().__init__(name=name, default_model=model)
        self.base_url = validate_http_url(base_url.rstrip("/"))
        self._api_key = api_key
        self.timeout_seconds = timeout_seconds
        self._extra_headers = dict(extra_headers) if extra_headers is not None else {}
        self._transport = post_json if transport is None else transport

    def __repr__(self) -> str:
        return (
            f"OpenAICompatibleProvider(name={self.name!r}, "
            f"model={self.default_model!r}, base_url={self.base_url!r})"
        )

    @classmethod
    def from_env(
        cls,
        *,
        name: str = "openai",
        model: str = "gpt-4o-mini",
        api_key_env: str = "OPENAI_API_KEY",
        base_url_env: str = "OPENAI_BASE_URL",
        timeout_seconds: float = 30.0,
        transport: HttpTransport | None = None,
    ) -> OpenAICompatibleProvider:
        """Create a provider reading credentials and base URL from environment variables."""
        api_key = os.environ.get(api_key_env)
        base_url = os.environ.get(base_url_env, "https://api.openai.com/v1")
        return cls(
            name=name,
            model=model,
            api_key=api_key,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
            transport=transport,
        )

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        model = self.resolve_model(request)
        url = f"{self.base_url}/chat/completions"

        headers = dict(self._extra_headers)
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict[str, Any] = {
            "model": model,
            "messages": [msg.to_dict() for msg in request.messages],
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        start = time.perf_counter()
        raw = self._transport(url, payload, headers, self.timeout_seconds)
        latency_ms = (time.perf_counter() - start) * 1000.0

        choices = raw.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError("OpenAI-compatible response missing non-empty 'choices'")
        first = choices[0]
        if not isinstance(first, dict):
            raise ProviderError("OpenAI-compatible response choice is not an object")
        message = first.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ProviderError("OpenAI-compatible response missing string 'message.content'")

        raw_usage = raw.get("usage")
        if isinstance(raw_usage, dict):
            usage = TokenUsage(
                prompt_tokens=int(raw_usage.get("prompt_tokens", 0)),
                completion_tokens=int(raw_usage.get("completion_tokens", 0)),
            )
        else:
            usage = TokenUsage()

        return ProviderResponse(
            content=message["content"],
            model=str(raw.get("model", model)),
            provider=self.name,
            usage=usage,
            latency_ms=latency_ms,
            raw=raw,
        )
