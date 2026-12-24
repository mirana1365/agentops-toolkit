"""In-memory RunStore implementation for tests and ephemeral sessions."""

from __future__ import annotations

import threading

from agentops_toolkit.core.models import AgentRun, EvaluationReport


class InMemoryStore:
    """Thread-safe in-memory store implementing the RunStore protocol."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._runs: dict[str, AgentRun] = {}
        self._run_order: list[str] = []
        self._evaluations: dict[str, list[EvaluationReport]] = {}

    def save_run(self, run: AgentRun) -> None:
        with self._lock:
            if run.run_id not in self._runs:
                self._run_order.append(run.run_id)
            self._runs[run.run_id] = run

    def get_run(self, run_id: str) -> AgentRun | None:
        with self._lock:
            return self._runs.get(run_id)

    def list_runs(self, limit: int = 50, agent_name: str | None = None) -> list[AgentRun]:
        if limit <= 0:
            return []
        with self._lock:
            ordered = [self._runs[run_id] for run_id in reversed(self._run_order)]
        if agent_name is not None:
            ordered = [run for run in ordered if run.agent_name == agent_name]
        return ordered[:limit]

    def save_evaluation(self, report: EvaluationReport) -> None:
        with self._lock:
            self._evaluations.setdefault(report.run_id, []).append(report)

    def list_evaluations(self, run_id: str) -> list[EvaluationReport]:
        with self._lock:
            return list(self._evaluations.get(run_id, ()))
