"""Unit tests for core config, models, and protocols."""

from __future__ import annotations

import pytest

from agentops_toolkit.core import (
    AgentRun,
    ConfigurationError,
    Message,
    TokenUsage,
    ToolkitConfig,
)


def test_toolkit_config_from_env() -> None:
    cfg = ToolkitConfig.from_env(
        {
            "AGENTOPS_DB_PATH": "custom.db",
            "AGENTOPS_DEFAULT_PROVIDER": "mock-fast",
            "AGENTOPS_TIMEOUT_SECONDS": "12.5",
        }
    )
    assert cfg.db_path == "custom.db"
    assert cfg.default_provider == "mock-fast"
    assert cfg.request_timeout_seconds == 12.5


def test_toolkit_config_rejects_invalid_timeout() -> None:
    with pytest.raises(ConfigurationError):
        ToolkitConfig.from_env({"AGENTOPS_TIMEOUT_SECONDS": "not-a-number"})
    with pytest.raises(ConfigurationError):
        ToolkitConfig(request_timeout_seconds=0)


def test_agent_run_roundtrip_dict() -> None:
    run = AgentRun(
        run_id="r1",
        agent_name="assistant",
        provider_name="mock",
        model="mock-v1",
        prompt="hi",
        output="hello",
        latency_ms=3.5,
        usage=TokenUsage(prompt_tokens=1, completion_tokens=1),
        status="ok",
        trace_id="t1",
        metadata={"env": "test"},
    )
    restored = AgentRun.from_dict(run.to_dict())
    assert restored == run
    assert restored.usage.total_tokens == 2
    assert Message(role="user", content="hi").to_dict() == {"role": "user", "content": "hi"}
