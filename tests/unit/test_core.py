"""Unit tests for core config, models, and protocols."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

import agentops_toolkit.core as core_pkg
from agentops_toolkit.core import (
    SCHEMA_VERSION,
    AgentBenchmarkSummary,
    AgentConfigSnapshot,
    AgentExecutionError,
    AgentRun,
    ComparisonReport,
    ConfigurationError,
    DatasetCase,
    EvaluationReport,
    EvaluationResult,
    EvaluatorSpec,
    Message,
    NotFoundError,
    PolicyError,
    ProviderAuthError,
    ProviderBadRequestError,
    ProviderCapabilities,
    ProviderConnectionError,
    ProviderError,
    ProviderRateLimitError,
    ProviderRequest,
    ProviderResponse,
    ProviderResponseError,
    ProviderServerError,
    ProviderTimeoutError,
    RunManifest,
    StorageError,
    TokenUsage,
    ToolkitConfig,
    ToolkitError,
    ValidationError,
    canonical_json_sha256,
    sha256_text,
)
from agentops_toolkit.core import errors as core_errors
from agentops_toolkit.core import models as core_models

DIRECT_SUBCLASSES: tuple[tuple[type[ToolkitError], str, bool], ...] = (
    (ConfigurationError, "CONFIG_ERROR", False),
    (ValidationError, "VALIDATION_ERROR", False),
    (PolicyError, "POLICY_ERROR", False),
    (NotFoundError, "NOT_FOUND", False),
    (StorageError, "STORAGE_ERROR", False),
    (AgentExecutionError, "AGENT_EXECUTION_ERROR", False),
    (ProviderError, "PROVIDER_ERROR", False),
)

PROVIDER_SUBCLASSES: tuple[tuple[type[ProviderError], str, bool], ...] = (
    (ProviderAuthError, "PROVIDER_AUTH", False),
    (ProviderRateLimitError, "PROVIDER_RATE_LIMIT", True),
    (ProviderServerError, "PROVIDER_SERVER", False),
    (ProviderTimeoutError, "PROVIDER_TIMEOUT", True),
    (ProviderConnectionError, "PROVIDER_CONNECTION", True),
    (ProviderBadRequestError, "PROVIDER_BAD_REQUEST", False),
    (ProviderResponseError, "PROVIDER_RESPONSE", False),
)

ALL_ERROR_SPECS: tuple[tuple[type[ToolkitError], str, bool], ...] = (
    (ToolkitError, "TOOLKIT_ERROR", False),
    *DIRECT_SUBCLASSES,
    *PROVIDER_SUBCLASSES,
)


def test_toolkit_config_from_env() -> None:
    cfg = ToolkitConfig.from_env(
        {
            "AGENTOPS_DB_PATH": "custom.db",
            "AGENTOPS_DEFAULT_PROVIDER": "mock-fast",
            "AGENTOPS_TIMEOUT_SECONDS": "12.5",
        }
    )
    assert cfg.db_path == "custom.db"
    assert cfg.default_provider == "mock-fast"
    assert cfg.request_timeout_seconds == 12.5


def test_toolkit_config_rejects_invalid_timeout() -> None:
    with pytest.raises(ConfigurationError):
        ToolkitConfig.from_env({"AGENTOPS_TIMEOUT_SECONDS": "not-a-number"})
    with pytest.raises(PydanticValidationError):
        ToolkitConfig(request_timeout_seconds=0)


def test_agent_run_roundtrip_dict() -> None:
    run = AgentRun(
        run_id="r1",
        agent_name="assistant",
        provider_name="mock",
        model="mock-v1",
        prompt="hi",
        output="hello",
        latency_ms=3.5,
        usage=TokenUsage(prompt_tokens=1, completion_tokens=1),
        status="ok",
        trace_id="t1",
        metadata={"env": "test"},
    )
    restored = AgentRun.from_dict(run.to_dict())
    assert restored == run
    assert restored.usage.total_tokens == 2
    assert Message(role="user", content="hi").to_dict() == {"role": "user", "content": "hi"}


@pytest.mark.parametrize(("error_cls", "expected_code", "expected_retryable"), ALL_ERROR_SPECS)
def test_error_defaults_message_and_exports(
    error_cls: type[ToolkitError],
    expected_code: str,
    expected_retryable: bool,
) -> None:
    exc = error_cls("boom")
    assert str(exc) == "boom"
    assert exc.code == expected_code
    assert exc.retryable is expected_retryable
    assert not hasattr(exc, "error_code")
    assert error_cls.__name__ in core_pkg.__all__
    assert getattr(core_pkg, error_cls.__name__) is error_cls
    assert getattr(core_errors, error_cls.__name__) is error_cls


@pytest.mark.parametrize(("error_cls", "_code", "_retryable"), DIRECT_SUBCLASSES)
def test_direct_error_inheritance_and_catching(
    error_cls: type[ToolkitError],
    _code: str,
    _retryable: bool,
) -> None:
    assert error_cls.__bases__ == (ToolkitError,)
    with pytest.raises(ToolkitError) as exc_info:
        raise error_cls("direct failure")
    assert isinstance(exc_info.value, error_cls)
    assert str(exc_info.value) == "direct failure"


@pytest.mark.parametrize(("error_cls", "_code", "_retryable"), PROVIDER_SUBCLASSES)
def test_provider_error_inheritance_and_catching(
    error_cls: type[ProviderError],
    _code: str,
    _retryable: bool,
) -> None:
    assert error_cls.__bases__ == (ProviderError,)
    assert issubclass(error_cls, ToolkitError)
    with pytest.raises(ProviderError) as provider_exc:
        raise error_cls("provider failure")
    assert isinstance(provider_exc.value, error_cls)
    with pytest.raises(ToolkitError) as toolkit_exc:
        raise error_cls("provider failure")
    assert isinstance(toolkit_exc.value, ProviderError)


@pytest.mark.parametrize(("error_cls", "default_code", "default_retryable"), ALL_ERROR_SPECS)
def test_error_per_instance_overrides(
    error_cls: type[ToolkitError],
    default_code: str,
    default_retryable: bool,
) -> None:
    overridden = error_cls(
        "custom failure",
        code="CUSTOM_CODE",
        retryable=not default_retryable,
    )
    assert str(overridden) == "custom failure"
    assert overridden.code == "CUSTOM_CODE"
    assert overridden.retryable is (not default_retryable)

    fresh = error_cls("default failure")
    assert fresh.code == default_code
    assert fresh.retryable is default_retryable


def _build_all_models() -> tuple[BaseModel, ...]:
    msg = Message(role="user", content="hello")
    usage = TokenUsage(prompt_tokens=3, completion_tokens=5)
    caps = ProviderCapabilities(
        supports_seed=True,
        supports_system_role=True,
        supports_usage=True,
        requires_auth=False,
        is_local=True,
    )
    req = ProviderRequest(messages=(msg,), model="m1", temperature=0.5, max_tokens=16, seed=7)
    resp = ProviderResponse(content="world", model="m1", provider="fake", usage=usage)
    run = AgentRun(
        run_id="r1",
        agent_name="a1",
        provider_name="fake",
        model="m1",
        prompt="hello",
        output="world",
        latency_ms=2.5,
        usage=usage,
        status="ok",
    )
    spec = EvaluatorSpec(name="exact_match", version="1.0", config={"strip": True})
    case = DatasetCase(prompt="hello", expected="world", evaluators=[spec])
    result = EvaluationResult(evaluator="exact_match", passed=True, score=1.0, reason="ok")
    report = EvaluationReport(run_id="r1", results=(result,), passed=True, average_score=1.0)
    snapshot = AgentConfigSnapshot(agent_name="a1", provider_name="fake", resolved_models=["m1"])
    manifest = RunManifest(
        manifest_id="man-1",
        kind="benchmark",
        dataset_name="sample",
        dataset_sha256="abc123",
        case_count=1,
        evaluator_specs=[spec],
        agent_configs=[snapshot],
        retry_policy={"max_retries": 2},
        environment={"python_version": "3.11"},
    )
    summary = AgentBenchmarkSummary(
        agent_name="a1",
        provider_name="fake",
        resolved_models=["m1"],
        total_cases=1,
        total_trials=1,
        passed_cases=1,
        error_count=0,
        pass_rate=1.0,
        all_pass_rate=1.0,
        mean_score=1.0,
        std_dev_score=0.0,
        mean_latency_ms=2.5,
        p50_latency_ms=2.5,
        p95_latency_ms=2.5,
        prompt_tokens=3,
        completion_tokens=5,
        total_tokens=8,
    )
    comparison = ComparisonReport(
        baseline_id="b1",
        candidate_id="b2",
        dataset_match=True,
        evaluator_match=True,
        metric_deltas={"pass_rate": 0.0},
        cases={"regressed": [], "improved": [], "errored": [], "unchanged": ["c1"]},
        regression_passed=True,
    )
    return (
        msg,
        usage,
        caps,
        req,
        resp,
        run,
        spec,
        case,
        result,
        report,
        snapshot,
        manifest,
        summary,
        comparison,
    )


def test_models_exports_and_no_dataclasses() -> None:
    expected_exports = (
        "SCHEMA_VERSION",
        "AgentBenchmarkSummary",
        "AgentConfigSnapshot",
        "ComparisonReport",
        "ContentMode",
        "DatasetCase",
        "EvaluatorSpec",
        "ProviderCapabilities",
        "Role",
        "RunManifest",
        "RunStatus",
        "canonical_json_sha256",
        "sha256_text",
    )
    for name in expected_exports:
        assert name in core_pkg.__all__
        assert getattr(core_pkg, name) is getattr(core_models, name)
    assert SCHEMA_VERSION == "1.0"
    assert "dataclasses" not in Path(core_models.__file__).read_text(encoding="utf-8")


@pytest.mark.parametrize("instance", _build_all_models(), ids=lambda m: type(m).__name__)
def test_all_models_roundtrip_json_and_python(instance: BaseModel) -> None:
    cls = type(instance)
    assert cls.model_validate_json(instance.model_dump_json()) == instance
    assert cls.model_validate(instance.model_dump()) == instance


def test_models_extra_forbid_and_frozen() -> None:
    with pytest.raises(PydanticValidationError):
        Message.model_validate({"role": "user", "content": "hi", "extra_field": 1})

    msg = Message(role="user", content="hi")
    with pytest.raises(PydanticValidationError):
        msg.content = "mutated"  # type: ignore[misc]


def test_model_defaults_and_compatibility_contracts() -> None:
    usage = TokenUsage(prompt_tokens=2, completion_tokens=4)
    assert usage.total_tokens == 6
    assert usage.to_dict() == {"prompt_tokens": 2, "completion_tokens": 4, "total_tokens": 6}
    assert TokenUsage.from_dict(usage.to_dict()) == usage
    assert TokenUsage.model_validate_json(usage.model_dump_json()) == usage

    with pytest.raises(PydanticValidationError):
        TokenUsage.model_validate({"prompt_tokens": 2, "completion_tokens": 4, "total_tokens": 99})
    with pytest.raises(PydanticValidationError):
        TokenUsage.model_validate(
            {"prompt_tokens": 2, "completion_tokens": 4, "total_tokens": True}
        )

    resp = ProviderResponse(content="ok", model="m1", provider="fake")
    assert resp.usage_reported is False
    assert resp.raw is None

    run = AgentRun(
        run_id="r1",
        agent_name="a1",
        provider_name="fake",
        model="m1",
        prompt="hi",
        output="ok",
        latency_ms=1.0,
        usage=usage,
        status="cancelled",
    )
    assert run.schema_version == "1.0"
    assert run.usage_reported is False
    assert run.prompt_sha256 is None
    assert run.output_sha256 is None
    assert run.content_mode == "full"
    assert AgentRun.from_dict(run.to_dict()) == run

    result = EvaluationResult(evaluator="exact_match", passed=True, score=1.0, reason="ok")
    assert result.evaluator_version is None
    report = EvaluationReport(run_id="r1", results=(result,), passed=True, average_score=1.0)
    assert report.evaluation_id is None
    assert report.created_at is None
    assert report.schema_version == "1.0"
    report_dict = report.to_dict()
    assert isinstance(report_dict["results"], list)

    assert DatasetCase(prompt="hello").id is None
    snapshot = AgentConfigSnapshot(agent_name="a1", provider_name="fake")
    assert snapshot.system_prompt_sha256 is None


def test_agent_run_from_dict_fails_closed_on_invalid_status() -> None:
    payload = AgentRun(
        run_id="r1",
        agent_name="a1",
        provider_name="fake",
        model="m1",
        prompt="hi",
        output="ok",
        latency_ms=1.0,
        usage=TokenUsage(),
        status="ok",
    ).to_dict()
    payload["status"] = "unknown"
    with pytest.raises(PydanticValidationError):
        AgentRun.from_dict(payload)


def test_tuple_strict_vs_json_array_deserialization() -> None:
    req = ProviderRequest(messages=(Message(role="user", content="hi"),))
    json_payload = req.model_dump_json()
    assert isinstance(json.loads(json_payload)["messages"], list)
    assert ProviderRequest.model_validate_json(json_payload) == req
    with pytest.raises(PydanticValidationError):
        ProviderRequest.model_validate(json.loads(json_payload))

    report = EvaluationReport(
        run_id="r1",
        results=(EvaluationResult(evaluator="contains", passed=True, score=1.0, reason="ok"),),
        passed=True,
        average_score=1.0,
    )
    report_json = report.model_dump_json()
    assert isinstance(json.loads(report_json)["results"], list)
    assert EvaluationReport.model_validate_json(report_json) == report
    with pytest.raises(PydanticValidationError):
        EvaluationReport.model_validate(json.loads(report_json))


@pytest.mark.parametrize(
    ("factory", "kwargs"),
    [
        (TokenUsage, {"prompt_tokens": -1}),
        (TokenUsage, {"completion_tokens": -1}),
        (TokenUsage, {"prompt_tokens": "1"}),
        (TokenUsage, {"prompt_tokens": True}),
        (ProviderRequest, {"messages": ()}),
        (ProviderRequest, {"messages": (Message(role="user", content="hi"),), "temperature": -0.1}),
        (ProviderRequest, {"messages": (Message(role="user", content="hi"),), "temperature": 2.1}),
        (
            ProviderRequest,
            {"messages": (Message(role="user", content="hi"),), "temperature": "0.5"},
        ),
        (ProviderRequest, {"messages": (Message(role="user", content="hi"),), "max_tokens": 0}),
        (ProviderRequest, {"messages": (Message(role="user", content="hi"),), "max_tokens": -5}),
        (
            ProviderRequest,
            {"messages": (Message(role="user", content="hi"),), "timeout_seconds": 0},
        ),
        (
            ProviderRequest,
            {"messages": (Message(role="user", content="hi"),), "timeout_seconds": float("inf")},
        ),
        (ProviderResponse, {"content": "ok", "model": "m", "provider": "p", "latency_ms": -1.0}),
        (DatasetCase, {"prompt": ""}),
        (DatasetCase, {"prompt": "   \t\n"}),
        (EvaluationResult, {"evaluator": "e", "passed": True, "score": -0.01, "reason": "r"}),
        (EvaluationResult, {"evaluator": "e", "passed": True, "score": 1.01, "reason": "r"}),
        (EvaluationResult, {"evaluator": "e", "passed": 1, "score": 1.0, "reason": "r"}),
        (
            EvaluationReport,
            {"run_id": "r1", "results": (), "passed": True, "average_score": 1.5},
        ),
        (
            AgentConfigSnapshot,
            {"agent_name": "a", "provider_name": "p", "temperature": 2.5},
        ),
        (
            AgentConfigSnapshot,
            {"agent_name": "a", "provider_name": "p", "max_tokens": 0},
        ),
        (
            RunManifest,
            {
                "manifest_id": "m1",
                "kind": "eval",
                "dataset_name": "d",
                "dataset_sha256": "abc",
                "case_count": -1,
            },
        ),
        (
            RunManifest,
            {
                "manifest_id": "m1",
                "kind": "eval",
                "dataset_name": "d",
                "dataset_sha256": "abc",
                "case_count": 1,
                "repeats": 0,
            },
        ),
        (
            RunManifest,
            {
                "manifest_id": "m1",
                "kind": "eval",
                "dataset_name": "d",
                "dataset_sha256": "abc",
                "case_count": 1,
                "concurrency": 0,
            },
        ),
        (
            RunManifest,
            {
                "manifest_id": "m1",
                "kind": "eval",
                "dataset_name": "d",
                "dataset_sha256": "abc",
                "case_count": 1,
                "content_mode": "invalid",
            },
        ),
        (
            ComparisonReport,
            {
                "baseline_id": "b1",
                "candidate_id": "b2",
                "dataset_match": True,
                "evaluator_match": True,
                "cases": {"regressed": [], "improved": [], "errored": []},
                "regression_passed": True,
            },
        ),
        (
            ComparisonReport,
            {
                "baseline_id": "b1",
                "candidate_id": "b2",
                "dataset_match": True,
                "evaluator_match": True,
                "cases": {
                    "regressed": [],
                    "improved": [],
                    "errored": [],
                    "unchanged": [],
                    "unexpected": [],
                },
                "regression_passed": True,
            },
        ),
    ],
)
def test_model_validation_boundaries(factory: type[BaseModel], kwargs: dict[str, Any]) -> None:
    with pytest.raises(PydanticValidationError):
        factory(**kwargs)


def test_agent_run_content_mode_and_prompt_validation() -> None:
    with pytest.raises(PydanticValidationError):
        AgentRun(
            run_id="r1",
            agent_name="a",
            provider_name="p",
            model="m",
            prompt="   ",
            output="",
            latency_ms=0.0,
            usage=TokenUsage(),
            status="ok",
        )

    for mode in ("hash", "omit"):
        run = AgentRun(
            run_id="r1",
            agent_name="a",
            provider_name="p",
            model="m",
            content_mode=mode,
            prompt="",
            output="",
            latency_ms=0.0,
            usage=TokenUsage(),
            status="ok",
        )
        assert run.content_mode == mode


def test_sha256_and_canonical_json_hashing() -> None:
    digest = sha256_text("سلام")
    assert len(digest) == 64
    assert sha256_text("سلام") == digest
    assert sha256_text("سلام") != sha256_text("درود")

    obj_a = {"b": [1, {"z": True, "a": "متن"}], "a": 2}
    obj_b = json.loads('{ "a": 2,   "b": [1, { "a": "متن", "z": true }] }')
    assert canonical_json_sha256(obj_a) == canonical_json_sha256(obj_b)
    assert canonical_json_sha256(obj_a) != canonical_json_sha256({"a": 3})


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_comparison_report_metric_deltas_rejects_non_finite(bad_value: float) -> None:
    with pytest.raises(PydanticValidationError):
        ComparisonReport(
            baseline_id="b1",
            candidate_id="b2",
            dataset_match=True,
            evaluator_match=True,
            metric_deltas={"pass_rate": bad_value},
            cases={"regressed": [], "improved": [], "errored": [], "unchanged": []},
            regression_passed=True,
        )


def test_comparison_report_metric_deltas_finite_json_roundtrip() -> None:
    report = ComparisonReport(
        baseline_id="b1",
        candidate_id="b2",
        dataset_match=True,
        evaluator_match=True,
        metric_deltas={"pass_rate": -0.25, "mean_score": 0.0, "p95_latency_ms": 12.5, "tokens": 0},
        cases={"regressed": ["c1"], "improved": [], "errored": [], "unchanged": ["c2"]},
        regression_passed=False,
    )
    restored = ComparisonReport.model_validate_json(report.model_dump_json())
    assert restored == report


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_canonical_json_sha256_rejects_non_finite(bad_value: float) -> None:
    with pytest.raises(ValueError):
        canonical_json_sha256({"metric": bad_value})
    with pytest.raises(ValueError):
        canonical_json_sha256({"nested": [1, {"x": bad_value}]})


def _valid_summary_kwargs(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "agent_name": "a1",
        "provider_name": "fake",
        "total_cases": 2,
        "total_trials": 4,
        "passed_cases": 2,
        "error_count": 1,
        "pass_rate": 0.5,
        "all_pass_rate": 0.5,
        "mean_score": 0.5,
        "std_dev_score": 0.1,
        "mean_latency_ms": 5.0,
        "p50_latency_ms": 4.0,
        "p95_latency_ms": 8.0,
        "prompt_tokens": 3,
        "completion_tokens": 5,
        "total_tokens": 8,
    }
    base.update(overrides)
    return base


def test_agent_benchmark_summary_valid_invariants() -> None:
    strict_ok = AgentBenchmarkSummary(**_valid_summary_kwargs())
    assert strict_ok.total_tokens == 8

    boundary_ok = AgentBenchmarkSummary(
        **_valid_summary_kwargs(passed_cases=3, error_count=1, p50_latency_ms=8.0)
    )
    assert boundary_ok.passed_cases + boundary_ok.error_count == boundary_ok.total_trials
    assert boundary_ok.p50_latency_ms == boundary_ok.p95_latency_ms


@pytest.mark.parametrize(
    "overrides",
    [
        {"total_tokens": 9},
        {"passed_cases": 5, "error_count": 0},
        {"passed_cases": 0, "error_count": 5},
        {"passed_cases": 3, "error_count": 2},
        {"p50_latency_ms": 8.1, "p95_latency_ms": 8.0},
    ],
)
def test_agent_benchmark_summary_rejects_invariant_violations(overrides: dict[str, Any]) -> None:
    with pytest.raises(PydanticValidationError):
        AgentBenchmarkSummary(**_valid_summary_kwargs(**overrides))


def test_identifier_validation_for_agent_run_and_dataset_case() -> None:
    with pytest.raises(PydanticValidationError):
        AgentRun(
            run_id="",
            agent_name="a",
            provider_name="p",
            model="m",
            prompt="hi",
            output="ok",
            latency_ms=0.0,
            usage=TokenUsage(),
            status="ok",
        )

    missing_run_id: dict[str, Any] = {
        "agent_name": "a",
        "provider_name": "p",
        "model": "m",
        "prompt": "hi",
        "output": "ok",
        "latency_ms": 0.0,
        "usage": TokenUsage(),
        "status": "ok",
    }
    with pytest.raises(PydanticValidationError):
        AgentRun.model_validate(missing_run_id)

    valid_run = AgentRun(run_id="run-1", **missing_run_id)
    assert valid_run.run_id == "run-1"

    assert DatasetCase(prompt="hi").id is None
    assert DatasetCase(id=None, prompt="hi").id is None
    assert DatasetCase(id="case-1", prompt="hi").id == "case-1"
    with pytest.raises(PydanticValidationError):
        DatasetCase(id="", prompt="hi")
