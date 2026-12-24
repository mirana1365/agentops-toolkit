"""Unit tests for model providers, URL validation, and ProviderRegistry."""

from __future__ import annotations

from typing import Any

import pytest

from agentops_toolkit.core import (
    ConfigurationError,
    Message,
    NotFoundError,
    ProviderError,
    ProviderRequest,
    ValidationError,
)
from agentops_toolkit.providers import (
    MockProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    ProviderRegistry,
    validate_http_url,
)


def test_validate_http_url() -> None:
    assert validate_http_url("https://api.openai.com/v1") == "https://api.openai.com/v1"
    assert validate_http_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    with pytest.raises(ConfigurationError):
        validate_http_url("file:///etc/passwd")
    with pytest.raises(ConfigurationError):
        validate_http_url("ftp://example.com")


def test_mock_provider_deterministic_response() -> None:
    provider = MockProvider(responses={"ping": "pong"}, default_response="fallback", latency_ms=2.0)
    req = ProviderRequest(messages=(Message(role="user", content="ping"),))
    resp = provider.generate(req)
    assert resp.content == "pong"
    assert resp.provider == "mock"
    assert resp.usage.prompt_tokens == 1
    assert resp.usage.completion_tokens == 1
    assert resp.latency_ms >= 2.0
    assert len(provider.calls) == 1


def test_openai_compatible_provider_uses_injected_transport_and_hides_key_in_repr() -> None:
    captured: dict[str, Any] = {}

    def fake_transport(
        url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float
    ) -> dict[str, Any]:
        captured["url"] = url
        captured["payload"] = payload
        captured["headers"] = headers
        captured["timeout"] = timeout
        return {
            "model": "gpt-test",
            "choices": [{"message": {"content": "hello from fake openai"}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 4},
        }

    provider = OpenAICompatibleProvider(
        api_key="super-secret-key",
        model="gpt-test",
        base_url="https://example.test/v1/",
        timeout_seconds=15.0,
        transport=fake_transport,
    )
    assert "super-secret-key" not in repr(provider)

    resp = provider.generate(ProviderRequest(messages=(Message(role="user", content="hi"),)))
    assert resp.content == "hello from fake openai"
    assert resp.usage.total_tokens == 9
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer super-secret-key"
    assert captured["timeout"] == 15.0


def test_openai_compatible_provider_rejects_malformed_response() -> None:
    provider = OpenAICompatibleProvider(
        model="gpt-test",
        transport=lambda _u, _p, _h, _t: {"choices": []},
    )
    with pytest.raises(ProviderError):
        provider.generate(ProviderRequest(messages=(Message(role="user", content="hi"),)))


def test_ollama_provider_uses_injected_transport() -> None:
    captured: dict[str, Any] = {}

    def fake_transport(
        url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float
    ) -> dict[str, Any]:
        captured["url"] = url
        captured["payload"] = payload
        captured["timeout"] = timeout
        return {
            "model": "llama3.2",
            "message": {"role": "assistant", "content": "local reply"},
            "prompt_eval_count": 7,
            "eval_count": 2,
        }

    provider = OllamaProvider(
        model="llama3.2",
        base_url="http://127.0.0.1:11434/",
        timeout_seconds=45.0,
        transport=fake_transport,
    )
    resp = provider.generate(
        ProviderRequest(messages=(Message(role="user", content="hi"),), max_tokens=64)
    )
    assert resp.content == "local reply"
    assert resp.usage.prompt_tokens == 7
    assert resp.usage.completion_tokens == 2
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["payload"]["options"]["num_predict"] == 64
    assert captured["timeout"] == 45.0


def test_provider_registry() -> None:
    registry = ProviderRegistry()
    provider = MockProvider(name="p1")
    registry.register(provider)
    assert "p1" in registry
    assert registry.get("p1") is provider
    assert registry.names() == ["p1"]

    with pytest.raises(ValidationError):
        registry.register(provider)
    with pytest.raises(NotFoundError):
        registry.get("missing")
