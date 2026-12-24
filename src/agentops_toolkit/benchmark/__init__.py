"""Benchmark case loading, execution, and reporting."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agentops_toolkit.agents.base import BaseAgent
from agentops_toolkit.agents.runner import AgentRunner
from agentops_toolkit.core.errors import ValidationError
from agentops_toolkit.core.models import AgentRun, EvaluationReport
from agentops_toolkit.evaluation.suite import EvaluationSuite


@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    """Single prompt/expectation pair executed across candidate agents."""

    case_id: str
    prompt: str
    expected: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BenchmarkCaseResult:
    """Execution and evaluation outcome for one case and one agent."""

    case_id: str
    agent_name: str
    provider_name: str
    model: str
    run: AgentRun
    evaluation: EvaluationReport

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "agent_name": self.agent_name,
            "provider_name": self.provider_name,
            "model": self.model,
            "run_id": self.run.run_id,
            "status": self.run.status,
            "latency_ms": self.run.latency_ms,
            "passed": self.evaluation.passed,
            "average_score": self.evaluation.average_score,
            "output": self.run.output,
        }


@dataclass(frozen=True, slots=True)
class AgentBenchmarkSummary:
    """Aggregated benchmark metrics for a single agent/provider."""

    agent_name: str
    provider_name: str
    model: str
    total_cases: int
    passed_cases: int
    pass_rate: float
    average_score: float
    mean_latency_ms: float
    p95_latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "provider_name": self.provider_name,
            "model": self.model,
            "total_cases": self.total_cases,
            "passed_cases": self.passed_cases,
            "pass_rate": self.pass_rate,
            "average_score": self.average_score,
            "mean_latency_ms": self.mean_latency_ms,
            "p95_latency_ms": self.p95_latency_ms,
        }


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Complete output of a BenchmarkRunner execution."""

    summaries: tuple[AgentBenchmarkSummary, ...]
    results: tuple[BenchmarkCaseResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "summaries": [summary.to_dict() for summary in self.summaries],
            "results": [result.to_dict() for result in self.results],
        }


def _percentile_95(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[index]


def load_benchmark_cases(path: str | Path) -> list[BenchmarkCase]:
    """Load BenchmarkCase entries from a JSON file containing a list of objects."""
    raw_text = Path(path).read_text(encoding="utf-8")
    try:
        data: Any = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid benchmark JSON file {path}: {exc.msg}") from exc

    if not isinstance(data, list):
        raise ValidationError("Benchmark cases file must contain a JSON array")

    cases: list[BenchmarkCase] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict) or "prompt" not in item:
            raise ValidationError(
                f"Benchmark case at index {index} must be an object with 'prompt'"
            )
        case_id = str(item.get("id") or item.get("case_id") or f"case-{index + 1}")
        expected = str(item["expected"]) if item.get("expected") is not None else None
        raw_meta = item.get("metadata")
        metadata = dict(raw_meta) if isinstance(raw_meta, dict) else {}
        cases.append(
            BenchmarkCase(
                case_id=case_id,
                prompt=str(item["prompt"]),
                expected=expected,
                metadata=metadata,
            )
        )
    return cases


class BenchmarkRunner:
    """Executes benchmark cases across multiple agents and summarizes results."""

    def __init__(self, *, runner: AgentRunner | None = None) -> None:
        self.runner = AgentRunner() if runner is None else runner

    def run(
        self,
        agents: Sequence[BaseAgent],
        cases: Sequence[BenchmarkCase],
        suite: EvaluationSuite,
    ) -> BenchmarkReport:
        """Run all cases across each agent and return aggregated summaries."""
        all_results: list[BenchmarkCaseResult] = []
        summaries: list[AgentBenchmarkSummary] = []

        for agent in agents:
            agent_results: list[BenchmarkCaseResult] = []
            for case in cases:
                case_metadata = {"case_id": case.case_id, **case.metadata}
                run_record = self.runner.run(agent, case.prompt, metadata=case_metadata)
                evaluation = suite.evaluate(
                    run_record,
                    expected=case.expected,
                    metadata=case.metadata,
                )
                if self.runner.store is not None:
                    self.runner.store.save_evaluation(evaluation)

                case_result = BenchmarkCaseResult(
                    case_id=case.case_id,
                    agent_name=agent.name,
                    provider_name=run_record.provider_name,
                    model=run_record.model,
                    run=run_record,
                    evaluation=evaluation,
                )
                agent_results.append(case_result)
                all_results.append(case_result)

            total = len(agent_results)
            passed = sum(1 for item in agent_results if item.evaluation.passed)
            latencies = [item.run.latency_ms for item in agent_results]
            avg_score = (
                sum(item.evaluation.average_score for item in agent_results) / total
                if total
                else 0.0
            )
            mean_latency = sum(latencies) / total if total else 0.0
            summaries.append(
                AgentBenchmarkSummary(
                    agent_name=agent.name,
                    provider_name=agent.provider.name,
                    model=agent.provider.default_model,
                    total_cases=total,
                    passed_cases=passed,
                    pass_rate=(passed / total) if total else 0.0,
                    average_score=avg_score,
                    mean_latency_ms=mean_latency,
                    p95_latency_ms=_percentile_95(latencies),
                )
            )

        return BenchmarkReport(summaries=tuple(summaries), results=tuple(all_results))


def format_text_report(report: BenchmarkReport) -> str:
    """Format a BenchmarkReport as an aligned plain-text table."""
    header = (
        f"{'Agent':<18} {'Provider':<14} {'Model':<16} "
        f"{'Pass Rate':>9} {'Avg Score':>9} {'Mean ms':>9} {'P95 ms':>9}"
    )
    lines = [header, "-" * len(header)]
    for summary in report.summaries:
        lines.append(
            f"{summary.agent_name:<18} {summary.provider_name:<14} {summary.model:<16} "
            f"{summary.pass_rate * 100:>8.1f}% {summary.average_score:>9.3f} "
            f"{summary.mean_latency_ms:>9.2f} {summary.p95_latency_ms:>9.2f}"
        )
    return "\n".join(lines)


def format_markdown_report(report: BenchmarkReport) -> str:
    """Format a BenchmarkReport as a Markdown table."""
    lines = [
        (
            "| Agent | Provider | Model | Passed | Pass Rate | "
            "Avg Score | Mean Latency (ms) | P95 (ms) |"
        ),
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for summary in report.summaries:
        lines.append(
            f"| {summary.agent_name} | {summary.provider_name} | {summary.model} "
            f"| {summary.passed_cases}/{summary.total_cases} "
            f"| {summary.pass_rate * 100:.1f}% | {summary.average_score:.3f} "
            f"| {summary.mean_latency_ms:.2f} | {summary.p95_latency_ms:.2f} |"
        )
    return "\n".join(lines)
