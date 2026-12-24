"""Offline benchmark comparing two deterministic mock providers."""

from __future__ import annotations

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.benchmark import BenchmarkCase, BenchmarkRunner, format_markdown_report
from agentops_toolkit.evaluation import (
    ContainsEvaluator,
    EvaluationSuite,
    LatencyThresholdEvaluator,
)
from agentops_toolkit.providers import MockProvider
from agentops_toolkit.storage import InMemoryStore


def main() -> None:
    baseline = MockProvider(
        name="mock-baseline",
        model="mock-v1",
        responses={
            "What is the capital of France?": "Paris is the capital of France.",
            "Name a Python testing framework.": "pytest is a popular Python testing framework.",
            "Return the HTTP code for Not Found.": "404 Not Found",
        },
        latency_ms=12.0,
    )
    candidate = MockProvider(
        name="mock-fast",
        model="mock-v2-fast",
        responses={
            "What is the capital of France?": "Paris",
            "Name a Python testing framework.": "unittest",
            "Return the HTTP code for Not Found.": "404",
        },
        latency_ms=3.0,
    )

    cases = [
        BenchmarkCase("capital", "What is the capital of France?", expected="Paris"),
        BenchmarkCase("testing", "Name a Python testing framework.", expected="pytest"),
        BenchmarkCase("http-404", "Return the HTTP code for Not Found.", expected="404"),
    ]

    suite = EvaluationSuite(
        [
            ContainsEvaluator(case_sensitive=False),
            LatencyThresholdEvaluator(max_latency_ms=50.0),
        ]
    )
    store = InMemoryStore()
    runner = BenchmarkRunner(runner=AgentRunner(store=store))
    agents = [
        PromptAgent(name="baseline", provider=baseline),
        PromptAgent(name="candidate", provider=candidate),
    ]

    report = runner.run(agents, cases, suite)
    print(format_markdown_report(report))


if __name__ == "__main__":
    main()
