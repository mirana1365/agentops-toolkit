"""Built-in deterministic evaluators for agent outputs and run metrics."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any

from agentops_toolkit.core.models import AgentRun, EvaluationResult


class ExactMatchEvaluator:
    """Checks exact equality between agent output and expected text."""

    name = "exact_match"

    def __init__(self, *, strip: bool = True, case_sensitive: bool = False) -> None:
        self.strip = strip
        self.case_sensitive = case_sensitive

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        del metadata
        if expected is None:
            return EvaluationResult(
                evaluator=self.name,
                passed=False,
                score=0.0,
                reason="Missing expected value for exact_match",
            )
        actual = run.output
        target = expected
        if self.strip:
            actual = actual.strip()
            target = target.strip()
        if not self.case_sensitive:
            actual = actual.lower()
            target = target.lower()

        matched = actual == target
        return EvaluationResult(
            evaluator=self.name,
            passed=matched,
            score=1.0 if matched else 0.0,
            reason="Exact match succeeded" if matched else "Output did not match expected value",
            details={"expected": expected},
        )


class ContainsEvaluator:
    """Checks that required substrings appear in the agent output."""

    name = "contains"

    def __init__(
        self,
        *,
        substrings: Sequence[str] | None = None,
        case_sensitive: bool = False,
    ) -> None:
        self.substrings = tuple(substrings) if substrings is not None else ()
        self.case_sensitive = case_sensitive

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        del metadata
        targets = list(self.substrings)
        if expected is not None:
            targets.append(expected)
        if not targets:
            return EvaluationResult(
                evaluator=self.name,
                passed=False,
                score=0.0,
                reason="No target substrings provided",
            )

        haystack = run.output if self.case_sensitive else run.output.lower()
        missing = [
            item
            for item in targets
            if (item if self.case_sensitive else item.lower()) not in haystack
        ]
        matched_count = len(targets) - len(missing)
        score = matched_count / len(targets)
        passed = not missing
        reason = (
            "All required substrings present"
            if passed
            else f"Missing substrings: {', '.join(missing)}"
        )
        return EvaluationResult(
            evaluator=self.name,
            passed=passed,
            score=score,
            reason=reason,
            details={"missing": missing, "checked": targets},
        )


class RegexEvaluator:
    """Checks that agent output matches a regular expression pattern."""

    name = "regex"

    def __init__(self, pattern: str | None = None, *, flags: int = 0) -> None:
        self._compiled = re.compile(pattern, flags) if pattern is not None else None
        self._flags = flags

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        del metadata
        if self._compiled is not None:
            compiled = self._compiled
        elif expected is not None:
            try:
                compiled = re.compile(expected, self._flags)
            except re.error as exc:
                return EvaluationResult(
                    evaluator=self.name,
                    passed=False,
                    score=0.0,
                    reason=f"Invalid regex pattern: {exc}",
                )
        else:
            return EvaluationResult(
                evaluator=self.name,
                passed=False,
                score=0.0,
                reason="No regex pattern provided",
            )

        matched = compiled.search(run.output) is not None
        return EvaluationResult(
            evaluator=self.name,
            passed=matched,
            score=1.0 if matched else 0.0,
            reason="Pattern matched output" if matched else "Pattern did not match output",
            details={"pattern": compiled.pattern},
        )


class JsonValidEvaluator:
    """Checks that agent output is valid JSON and optionally has required top-level keys."""

    name = "json_valid"

    def __init__(self, *, required_keys: Sequence[str] | None = None) -> None:
        self.required_keys = tuple(required_keys) if required_keys is not None else ()

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        del expected, metadata
        try:
            parsed: Any = json.loads(run.output)
        except json.JSONDecodeError as exc:
            return EvaluationResult(
                evaluator=self.name,
                passed=False,
                score=0.0,
                reason=f"Invalid JSON: {exc.msg}",
            )

        if not self.required_keys:
            return EvaluationResult(
                evaluator=self.name,
                passed=True,
                score=1.0,
                reason="Valid JSON",
            )

        if not isinstance(parsed, dict):
            return EvaluationResult(
                evaluator=self.name,
                passed=False,
                score=0.0,
                reason="Expected top-level JSON object for required_keys check",
            )

        missing = [key for key in self.required_keys if key not in parsed]
        score = (len(self.required_keys) - len(missing)) / len(self.required_keys)
        passed = not missing
        return EvaluationResult(
            evaluator=self.name,
            passed=passed,
            score=score,
            reason=(
                "Valid JSON with all required keys"
                if passed
                else f"Missing required JSON keys: {', '.join(missing)}"
            ),
            details={"missing_keys": missing},
        )


class LatencyThresholdEvaluator:
    """Checks that run latency does not exceed a millisecond threshold."""

    name = "latency_threshold"

    def __init__(self, max_latency_ms: float) -> None:
        if max_latency_ms < 0:
            raise ValueError("max_latency_ms must be non-negative")
        self.max_latency_ms = float(max_latency_ms)

    def evaluate(
        self,
        run: AgentRun,
        *,
        expected: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EvaluationResult:
        del expected, metadata
        passed = run.latency_ms <= self.max_latency_ms
        return EvaluationResult(
            evaluator=self.name,
            passed=passed,
            score=1.0 if passed else 0.0,
            reason=(
                f"Latency {run.latency_ms:.2f}ms <= {self.max_latency_ms:.2f}ms"
                if passed
                else f"Latency {run.latency_ms:.2f}ms > {self.max_latency_ms:.2f}ms"
            ),
            details={"latency_ms": run.latency_ms, "max_latency_ms": self.max_latency_ms},
        )
