"""Minimal offline example demonstrating PromptAgent, AgentRunner, tracing, and SQLite."""

from __future__ import annotations

import tempfile
from pathlib import Path

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.observability import MetricsCollector, Tracer
from agentops_toolkit.providers import MockProvider
from agentops_toolkit.storage import SQLiteStore


def main() -> None:
    provider = MockProvider(
        name="mock-basic",
        model="mock-v1",
        responses={
            "Explain AgentOps in one sentence.": (
                "AgentOps applies tracing, evaluation, benchmarking, and persistence to AI agents."
            )
        },
        default_response="AgentOps ready.",
        latency_ms=4.2,
    )
    agent = PromptAgent(
        name="basic-assistant",
        provider=provider,
        system_prompt="Answer clearly in one sentence.",
    )
    tracer = Tracer()
    metrics = MetricsCollector()

    with tempfile.TemporaryDirectory() as tmp_dir:
        store = SQLiteStore(Path(tmp_dir) / "basic.db")
        runner = AgentRunner(store=store, tracer=tracer, metrics=metrics)
        run = runner.run(agent, "Explain AgentOps in one sentence.")
        persisted = store.get_run(run.run_id)

    print(f"Run ID:    {run.run_id}")
    print(f"Output:    {run.output}")
    print(f"Latency:   {run.latency_ms:.2f} ms")
    print(f"Persisted: {persisted is not None}")
    print(f"Spans:     {len(tracer.spans())}")
    print(f"Metrics:   {metrics.snapshot()}")


if __name__ == "__main__":
    main()
