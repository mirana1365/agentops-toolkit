"""Unit tests for InMemoryStore and SQLiteStore."""

from __future__ import annotations

from pathlib import Path

from agentops_toolkit.core import AgentRun, EvaluationReport, EvaluationResult, TokenUsage
from agentops_toolkit.storage import InMemoryStore, SQLiteStore


def _make_run(run_id: str, agent_name: str = "a1") -> AgentRun:
    return AgentRun(
        run_id=run_id,
        agent_name=agent_name,
        provider_name="mock",
        model="mock-v1",
        prompt="hello",
        output="world",
        latency_ms=4.5,
        usage=TokenUsage(prompt_tokens=1, completion_tokens=1),
        status="ok",
        metadata={"tag": "unit"},
    )


def test_in_memory_store_crud() -> None:
    store = InMemoryStore()
    r1 = _make_run("1", "alpha")
    r2 = _make_run("2", "beta")
    store.save_run(r1)
    store.save_run(r2)

    assert store.get_run("1") == r1
    assert [r.run_id for r in store.list_runs(limit=10)] == ["2", "1"]
    assert [r.run_id for r in store.list_runs(agent_name="alpha")] == ["1"]

    report = EvaluationReport(
        run_id="1",
        results=(EvaluationResult(evaluator="contains", passed=True, score=1.0, reason="ok"),),
        passed=True,
        average_score=1.0,
    )
    store.save_evaluation(report)
    assert store.list_evaluations("1") == [report]


def test_sqlite_store_persistence_and_parameterized_queries(tmp_path: Path) -> None:
    db_file = tmp_path / "runs.db"
    store = SQLiteStore(db_file)
    r1 = _make_run("run-1", "alpha")
    # Verify quotes and SQL-like payloads are safely parameterized.
    injection_agent = "alpha' OR '1'='1"
    r2 = _make_run("run-2", injection_agent)
    store.save_run(r1)
    store.save_run(r2)

    assert store.get_run("run-1") == r1
    assert [r.run_id for r in store.list_runs(agent_name=injection_agent)] == ["run-2"]
    assert len(store.list_runs(agent_name="alpha")) == 1

    report = EvaluationReport(
        run_id="run-1",
        results=(
            EvaluationResult(
                evaluator="exact_match",
                passed=True,
                score=1.0,
                reason="matched",
                details={"k": "v"},
            ),
        ),
        passed=True,
        average_score=1.0,
    )
    store.save_evaluation(report)
    reopened = SQLiteStore(db_file)
    assert reopened.list_evaluations("run-1") == [report]
