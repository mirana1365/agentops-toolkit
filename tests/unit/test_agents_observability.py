"""Unit tests for AgentRunner, PromptAgent, and observability helpers."""

from __future__ import annotations

import io
import json

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.core import ProviderError, ProviderRequest
from agentops_toolkit.observability import MetricsCollector, StructuredLogger, Tracer
from agentops_toolkit.providers import MockProvider
from agentops_toolkit.storage import InMemoryStore


def test_runner_records_trace_metrics_logs_and_storage() -> None:
    stream = io.StringIO()
    tracer = Tracer()
    metrics = MetricsCollector()
    logger = StructuredLogger(stream=stream)
    store = InMemoryStore()
    provider = MockProvider(responses={"hello": "world"}, latency_ms=2.5)
    agent = PromptAgent(name="greeter", provider=provider, system_prompt="Be brief.")

    runner = AgentRunner(store=store, tracer=tracer, metrics=metrics, logger=logger)
    run = runner.run(agent, "hello", metadata={"api_key": "should-not-leak"})

    assert run.status == "ok"
    assert run.output == "world"
    assert run.trace_id is not None
    assert store.get_run(run.run_id) == run
    assert len(tracer.spans()) == 1
    assert tracer.spans()[0].status == "ok"
    assert (
        metrics.get_counter(
            "agent.runs.total",
            tags={"agent": "greeter", "provider": "mock", "status": "ok"},
        )
        == 1.0
    )
    log_record = json.loads(stream.getvalue().strip())
    assert log_record["event"] == "agent_run_completed"
    assert log_record["total_tokens"] == run.usage.total_tokens


def test_logger_redacts_secret_fields() -> None:
    stream = io.StringIO()
    logger = StructuredLogger(stream=stream)
    logger.log(
        "INFO",
        "request",
        api_key="sk-secret",
        headers={"Authorization": "Bearer abc"},
        total_tokens=42,
    )
    data = json.loads(stream.getvalue().strip())
    assert data["api_key"] == "[REDACTED]"
    assert data["headers"]["Authorization"] == "[REDACTED]"
    assert data["total_tokens"] == 42


def test_runner_captures_provider_errors() -> None:
    def boom(_req: ProviderRequest) -> str:
        raise ProviderError("upstream failure")

    tracer = Tracer()
    store = InMemoryStore()
    agent = PromptAgent(name="failing", provider=MockProvider(responder=boom))
    runner = AgentRunner(store=store, tracer=tracer)

    run = runner.run(agent, "trigger")
    assert run.status == "error"
    assert run.error is not None and "upstream failure" in run.error
    assert tracer.spans()[0].status == "error"
    assert store.get_run(run.run_id) == run
