"""Structural protocols decoupling toolkit components."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from agentops_toolkit.core.models import (
    AgentRun,
    EvaluationReport,
    EvaluationResult,
    ProviderRequest,
    ProviderResponse,
)


@runtime_checkable
class ModelProvider(Protocol):
    """Protocol implemented by all model providers."""

    name: str
    default_model: str

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Generate a normalized response for the provided request."""
        ...


@runtime_checkable
class Evaluator(Protocol):
    """Protocol implemented by deterministic or custom evaluators."""

    name: str

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        """Evaluate an agent run and return a scored result."""
        ...


@runtime_checkable
class RunStore(Protocol):
    """Protocol implemented by run and evaluation persistence backends."""

    def save_run(self, run: AgentRun) -> None:
        """Persist an agent run."""
        ...

    def get_run(self, run_id: str) -> AgentRun | None:
        """Retrieve a run by ID, or None if not found."""
        ...

    def list_runs(self, limit: int = 50, agent_name: str | None = None) -> list[AgentRun]:
        """List recent runs, optionally filtered by agent name."""
        ...

    def save_evaluation(self, report: EvaluationReport) -> None:
        """Persist an evaluation report associated with an existing run."""
        ...

    def list_evaluations(self, run_id: str) -> list[EvaluationReport]:
        """List evaluation reports stored for the given run ID."""
        ...
