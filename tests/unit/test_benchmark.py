"""Unit tests for BenchmarkRunner and report formatting."""

from __future__ import annotations

from pathlib import Path

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.benchmark import (
    BenchmarkRunner,
    format_markdown_report,
    format_text_report,
    load_benchmark_cases,
)
from agentops_toolkit.evaluation import ContainsEvaluator, EvaluationSuite
from agentops_toolkit.providers import MockProvider
from agentops_toolkit.storage import InMemoryStore


def test_benchmark_runner_and_formatters() -> None:
    cases_path = Path(__file__).parents[1] / "fixtures" / "benchmark_cases.json"
    cases = load_benchmark_cases(cases_path)
    assert len(cases) == 2

    good = MockProvider(
        name="good",
        model="m1",
        responses={
            "What is the capital of France?": "Paris",
            "Return JSON ok": '{"status": "ok"}',
        },
        latency_ms=5.0,
    )
    partial = MockProvider(
        name="partial",
        model="m2",
        responses={"What is the capital of France?": "Lyon"},
        default_response='{"status": "ok"}',
        latency_ms=2.0,
    )

    store = InMemoryStore()
    bench = BenchmarkRunner(runner=AgentRunner(store=store))
    suite = EvaluationSuite([ContainsEvaluator(case_sensitive=False)])
    report = bench.run(
        [
            PromptAgent(name="agent-good", provider=good),
            PromptAgent(name="agent-partial", provider=partial),
        ],
        cases,
        suite,
    )

    assert len(report.summaries) == 2
    assert report.summaries[0].pass_rate == 1.0
    assert report.summaries[1].pass_rate == 0.5
    assert "agent-good" in format_text_report(report)
    assert "| agent-partial |" in format_markdown_report(report)
    assert len(store.list_runs()) == 4
