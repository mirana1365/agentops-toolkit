"""Framework-agnostic service layer for CLI and HTTP API handlers."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agentops_toolkit.agents.prompt_agent import PromptAgent
from agentops_toolkit.agents.runner import AgentRunner
from agentops_toolkit.benchmark import BenchmarkCase, BenchmarkRunner
from agentops_toolkit.core.errors import NotFoundError, ValidationError
from agentops_toolkit.core.models import AgentRun, EvaluationReport
from agentops_toolkit.core.protocols import Evaluator, RunStore
from agentops_toolkit.evaluation import (
    ContainsEvaluator,
    EvaluationSuite,
    ExactMatchEvaluator,
    JsonValidEvaluator,
    LatencyThresholdEvaluator,
    RegexEvaluator,
)
from agentops_toolkit.observability import MetricsCollector, StructuredLogger, Tracer
from agentops_toolkit.providers import ProviderRegistry


def build_evaluator(name: str, *, config: dict[str, Any] | None = None) -> Evaluator:
    """Instantiate a built-in evaluator by name."""
    params = {} if config is None else config
    normalized = name.strip().lower()
    if normalized == "exact_match":
        return ExactMatchEvaluator(
            strip=bool(params.get("strip", True)),
            case_sensitive=bool(params.get("case_sensitive", False)),
        )
    if normalized == "contains":
        raw_substrings = params.get("substrings")
        substrings = (
            [str(item) for item in raw_substrings] if isinstance(raw_substrings, list) else None
        )
        return ContainsEvaluator(
            substrings=substrings,
            case_sensitive=bool(params.get("case_sensitive", False)),
        )
    if normalized == "regex":
        pattern = params.get("pattern")
        return RegexEvaluator(pattern=str(pattern) if pattern is not None else None)
    if normalized == "json_valid":
        raw_keys = params.get("required_keys")
        required_keys = [str(item) for item in raw_keys] if isinstance(raw_keys, list) else None
        return JsonValidEvaluator(required_keys=required_keys)
    if normalized == "latency_threshold":
        raw_max = params.get("max_latency_ms", 1000.0)
        return LatencyThresholdEvaluator(max_latency_ms=float(raw_max))
    raise ValidationError(f"Unknown evaluator: {name!r}")


class AgentOpsService:
    """Coordinates providers, instrumented runner, evaluation, benchmarks, and storage."""

    def __init__(
        self,
        *,
        registry: ProviderRegistry,
        store: RunStore,
        tracer: Tracer | None = None,
        metrics: MetricsCollector | None = None,
        logger: StructuredLogger | None = None,
    ) -> None:
        self.registry = registry
        self.store = store
        self.tracer = Tracer() if tracer is None else tracer
        self.metrics = MetricsCollector() if metrics is None else metrics
        self.logger = logger
        self.runner = AgentRunner(
            store=self.store,
            tracer=self.tracer,
            metrics=self.metrics,
            logger=self.logger,
        )
        self.benchmark_runner = BenchmarkRunner(runner=self.runner)

    def list_providers(self) -> list[str]:
        return self.registry.names()

    def execute_run(
        self,
        *,
        prompt: str,
        provider_name: str,
        agent_name: str = "default",
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
        metadata: dict[str, Any] | None = None,
    ) -> AgentRun:
        if not prompt.strip():
            raise ValidationError("prompt must not be empty")
        provider = self.registry.get(provider_name)
        agent = PromptAgent(
            name=agent_name,
            provider=provider,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
        )
        return self.runner.run(agent, prompt, metadata=metadata)

    def get_run(self, run_id: str) -> AgentRun:
        record = self.store.get_run(run_id)
        if record is None:
            raise NotFoundError(f"Run {run_id!r} not found")
        return record

    def list_runs(self, *, limit: int = 50, agent_name: str | None = None) -> list[AgentRun]:
        return self.store.list_runs(limit=limit, agent_name=agent_name)

    def evaluate_run(
        self,
        *,
        run_id: str,
        evaluator_names: Sequence[str],
        expected: str | None = None,
        evaluator_configs: dict[str, dict[str, Any]] | None = None,
    ) -> EvaluationReport:
        record = self.get_run(run_id)
        configs = {} if evaluator_configs is None else evaluator_configs
        evaluators = [build_evaluator(name, config=configs.get(name)) for name in evaluator_names]
        if not evaluators:
            raise ValidationError("At least one evaluator name must be provided")
        report = EvaluationSuite(evaluators).evaluate(record, expected=expected)
        self.store.save_evaluation(report)
        return report

    def run_benchmark(
        self,
        *,
        provider_names: Sequence[str],
        cases: Sequence[BenchmarkCase],
        evaluator_names: Sequence[str] = ("contains",),
    ) -> dict[str, Any]:
        if not provider_names:
            raise ValidationError("At least one provider must be specified")
        if not cases:
            raise ValidationError("At least one benchmark case must be specified")
        agents = [
            PromptAgent(name=f"bench-{name}", provider=self.registry.get(name))
            for name in provider_names
        ]
        suite = EvaluationSuite([build_evaluator(name) for name in evaluator_names])
        report = self.benchmark_runner.run(agents, cases, suite)
        return report.to_dict()
