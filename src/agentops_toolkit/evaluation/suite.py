"""Evaluation suite composing multiple evaluators."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agentops_toolkit.core.models import AgentRun, EvaluationReport
from agentops_toolkit.core.protocols import Evaluator


class EvaluationSuite:
    """Runs a collection of evaluators against an AgentRun."""

    def __init__(self, evaluators: Sequence[Evaluator]) -> None:
        self.evaluators = tuple(evaluators)

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationReport:
        """Evaluate a run across all configured evaluators and aggregate the score."""
        results = tuple(
            evaluator.evaluate(run, expected=expected, metadata=metadata)
            for evaluator in self.evaluators
        )
        if not results:
            return EvaluationReport(
                run_id=run.run_id,
                results=(),
                passed=True,
                average_score=1.0,
            )

        passed = all(result.passed for result in results)
        average_score = sum(result.score for result in results) / len(results)
        return EvaluationReport(
            run_id=run.run_id,
            results=results,
            passed=passed,
            average_score=average_score,
        )
