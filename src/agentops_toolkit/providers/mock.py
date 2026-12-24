"""Deterministic mock provider for offline testing, demos, and CI."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping

from agentops_toolkit.core.models import ProviderRequest, ProviderResponse, TokenUsage
from agentops_toolkit.providers.base import BaseProvider


def _estimate_tokens(text: str) -> int:
    stripped = text.strip()
    return len(stripped.split()) if stripped else 0


class MockProvider(BaseProvider):
    """In-memory deterministic model provider."""

    def __init__(
        self,
        *,
        name: str = "mock",
        model: str = "mock-v1",
        responses: Mapping[str, str] | None = None,
        default_response: str = "Mock response.",
        responder: Callable[[ProviderRequest], str] | None = None,
        latency_ms: float = 1.0,
    ) -> None:
        super().__init__(name=name, default_model=model)
        self._responses = dict(responses) if responses is not None else {}
        self._default_response = default_response
        self._responder = responder
        self._latency_ms = max(0.0, latency_ms)
        self.calls: list[ProviderRequest] = []

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        start = time.perf_counter()
        self.calls.append(request)

        last_user = next(
            (msg.content for msg in reversed(request.messages) if msg.role == "user"),
            "",
        )
        if self._responder is not None:
            content = self._responder(request)
        else:
            content = self._responses.get(last_user, self._default_response)

        prompt_tokens = sum(_estimate_tokens(msg.content) for msg in request.messages)
        completion_tokens = _estimate_tokens(content)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        reported_latency = max(elapsed_ms, self._latency_ms)

        return ProviderResponse(
            content=content,
            model=self.resolve_model(request),
            provider=self.name,
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            ),
            latency_ms=reported_latency,
        )
