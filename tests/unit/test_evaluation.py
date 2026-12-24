"""Unit tests for built-in evaluators and EvaluationSuite."""

from __future__ import annotations

from agentops_toolkit.core import AgentRun, TokenUsage
from agentops_toolkit.evaluation import (
    ContainsEvaluator,
    EvaluationSuite,
    ExactMatchEvaluator,
    JsonValidEvaluator,
    LatencyThresholdEvaluator,
    RegexEvaluator,
)


def _make_run(output: str, latency_ms: float = 10.0) -> AgentRun:
    return AgentRun(
        run_id="run-1",
        agent_name="test-agent",
        provider_name="mock",
        model="mock-v1",
        prompt="p",
        output=output,
        latency_ms=latency_ms,
        usage=TokenUsage(),
        status="ok",
    )


def test_exact_match_evaluator() -> None:
    ev = ExactMatchEvaluator()
    assert ev.evaluate(_make_run("  Paris "), expected="paris").passed
    assert not ev.evaluate(_make_run("Lyon"), expected="Paris").passed


def test_contains_evaluator() -> None:
    ev = ContainsEvaluator(substrings=["capital"], case_sensitive=False)
    res_ok = ev.evaluate(_make_run("Paris is the capital of France"), expected="paris")
    assert res_ok.passed and res_ok.score == 1.0

    res_partial = ev.evaluate(_make_run("Capital city"), expected="paris")
    assert not res_partial.passed and res_partial.score == 0.5


def test_regex_evaluator() -> None:
    ev = RegexEvaluator(r"\b\d{3}\b")
    assert ev.evaluate(_make_run("HTTP 404 Not Found")).passed
    assert not ev.evaluate(_make_run("No digits here")).passed


def test_json_valid_evaluator() -> None:
    ev = JsonValidEvaluator(required_keys=["status", "answer"])
    assert ev.evaluate(_make_run('{"status": "ok", "answer": 42}')).passed
    partial = ev.evaluate(_make_run('{"status": "ok"}'))
    assert not partial.passed and partial.score == 0.5
    assert not ev.evaluate(_make_run("not-json")).passed


def test_latency_threshold_and_suite() -> None:
    suite = EvaluationSuite(
        [
            ContainsEvaluator(case_sensitive=False),
            LatencyThresholdEvaluator(max_latency_ms=20.0),
        ]
    )
    ok_report = suite.evaluate(_make_run("Paris", latency_ms=10.0), expected="paris")
    assert ok_report.passed and ok_report.average_score == 1.0

    slow_report = suite.evaluate(_make_run("Paris", latency_ms=50.0), expected="paris")
    assert not slow_report.passed and slow_report.average_score == 0.5
