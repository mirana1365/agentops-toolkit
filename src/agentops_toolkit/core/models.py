"""Core immutable domain and reproducibility models shared across toolkit layers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

SCHEMA_VERSION = "1.0"

Role = Literal["system", "user", "assistant", "tool"]
RunStatus = Literal["ok", "error", "cancelled"]
ContentMode = Literal["full", "hash", "omit"]

_STRICT_MODEL_CONFIG = ConfigDict(extra="forbid", frozen=True, strict=True)
_COMPARISON_CASE_KEYS = frozenset({"regressed", "improved", "errored", "unchanged"})


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(tz=UTC).isoformat()


def sha256_text(text: str) -> str:
    """Return the lowercase hexadecimal SHA-256 digest of UTF-8 encoded text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json_sha256(data: Any) -> str:
    """Return a deterministic SHA-256 digest for JSON-serializable data."""
    canonical = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class Message(BaseModel):
    """A single chat message passed to or returned from a model provider."""

    model_config = _STRICT_MODEL_CONFIG

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


class TokenUsage(BaseModel):
    """Token consumption reported by a model provider."""

    model_config = _STRICT_MODEL_CONFIG

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @model_validator(mode="before")
    @classmethod
    def _validate_computed_total_tokens(cls, data: Any) -> Any:
        if not isinstance(data, Mapping) or "total_tokens" not in data:
            return data
        total = data["total_tokens"]
        if isinstance(total, bool) or not isinstance(total, int):
            raise ValueError("total_tokens must be an integer")
        prompt = data.get("prompt_tokens", 0)
        completion = data.get("completion_tokens", 0)
        if (
            not isinstance(prompt, bool)
            and isinstance(prompt, int)
            and not isinstance(completion, bool)
            and isinstance(completion, int)
            and total != prompt + completion
        ):
            raise ValueError("total_tokens must equal prompt_tokens + completion_tokens")
        return {key: value for key, value in data.items() if key != "total_tokens"}

    def to_dict(self) -> dict[str, int]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TokenUsage:
        return cls.model_validate(dict(data))


class ProviderCapabilities(BaseModel):
    """Static capability flags exposed by a model provider."""

    model_config = _STRICT_MODEL_CONFIG

    supports_seed: bool
    supports_system_role: bool
    supports_usage: bool
    requires_auth: bool
    is_local: bool


class ProviderRequest(BaseModel):
    """Normalized request passed to a model provider."""

    model_config = _STRICT_MODEL_CONFIG

    messages: tuple[Message, ...] = Field(min_length=1)
    model: str | None = None
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, gt=0)
    seed: int | None = None
    timeout_seconds: float | None = Field(default=None, gt=0.0, allow_inf_nan=False)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderResponse(BaseModel):
    """Normalized response returned by a model provider."""

    model_config = _STRICT_MODEL_CONFIG

    content: str
    model: str
    provider: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    usage_reported: bool = False
    latency_ms: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    finish_reason: str | None = None
    system_fingerprint: str | None = None
    tool_calls_ignored: bool = False
    truncated: bool = False
    raw: dict[str, Any] | None = None


class AgentRun(BaseModel):
    """Recorded execution of an agent invocation."""

    model_config = _STRICT_MODEL_CONFIG

    run_id: str = Field(min_length=1)
    schema_version: str = SCHEMA_VERSION
    agent_name: str
    provider_name: str
    model: str
    requested_model: str | None = None
    content_mode: ContentMode = "full"
    prompt: str
    prompt_sha256: str | None = None
    output: str
    output_sha256: str | None = None
    latency_ms: float = Field(ge=0.0, allow_inf_nan=False)
    usage: TokenUsage
    usage_reported: bool = False
    status: RunStatus
    error_code: str | None = None
    error: str | None = None
    truncated: bool = False
    tool_calls_ignored: bool = False
    created_at: str = Field(default_factory=utc_now_iso)
    trace_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_full_content_prompt(self) -> AgentRun:
        if self.content_mode == "full" and not self.prompt.strip():
            raise ValueError("prompt must not be empty or whitespace-only when content_mode='full'")
        return self

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AgentRun:
        return cls.model_validate(dict(data))


class EvaluatorSpec(BaseModel):
    """Serialized identity and configuration of an evaluator for reproducibility manifests."""

    model_config = _STRICT_MODEL_CONFIG

    name: str
    version: str
    config: dict[str, Any] = Field(default_factory=dict)


class DatasetCase(BaseModel):
    """Single dataset item used for evaluation or benchmarking."""

    model_config = _STRICT_MODEL_CONFIG

    id: str | None = Field(default=None, min_length=1)
    prompt: str
    expected: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    evaluators: list[EvaluatorSpec] | None = None

    @field_validator("prompt")
    @classmethod
    def _validate_non_empty_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be empty or whitespace-only")
        return value


class EvaluationResult(BaseModel):
    """Result emitted by a single evaluator on an agent run."""

    model_config = _STRICT_MODEL_CONFIG

    evaluator: str
    evaluator_version: str | None = None
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    reason: str
    details: dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


class EvaluationReport(BaseModel):
    """Aggregated outcome of running an evaluation suite on a single run."""

    model_config = _STRICT_MODEL_CONFIG

    evaluation_id: str | None = None
    schema_version: str = SCHEMA_VERSION
    run_id: str
    manifest_id: str | None = None
    results: tuple[EvaluationResult, ...]
    passed: bool
    average_score: float = Field(ge=0.0, le=1.0)
    created_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = self.model_dump()
        data["results"] = [item.to_dict() for item in self.results]
        return data


class AgentConfigSnapshot(BaseModel):
    """Reproducibility snapshot of an agent and provider configuration."""

    model_config = _STRICT_MODEL_CONFIG

    agent_name: str
    provider_name: str
    requested_model: str | None = None
    resolved_models: list[str] = Field(default_factory=list)
    system_prompt_sha256: str | None = None
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, gt=0)
    seed: int | None = None


class RunManifest(BaseModel):
    """Immutable reproducibility manifest for an eval, benchmark, or replay execution."""

    model_config = _STRICT_MODEL_CONFIG

    manifest_id: str
    schema_version: str = SCHEMA_VERSION
    kind: Literal["eval", "benchmark", "replay"]
    created_at: str = Field(default_factory=utc_now_iso)
    dataset_name: str
    dataset_sha256: str
    case_count: int = Field(ge=0)
    source_manifest_id: str | None = None
    evaluator_specs: list[EvaluatorSpec] = Field(default_factory=list)
    agent_configs: list[AgentConfigSnapshot] = Field(default_factory=list)
    repeats: int = Field(default=1, ge=1)
    concurrency: int = Field(default=1, ge=1)
    content_mode: ContentMode = "full"
    retry_policy: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)


class AgentBenchmarkSummary(BaseModel):
    """Aggregated benchmark metrics for a single agent across dataset trials."""

    model_config = _STRICT_MODEL_CONFIG

    agent_name: str
    provider_name: str
    requested_model: str | None = None
    resolved_models: list[str] = Field(default_factory=list)
    total_cases: int = Field(ge=0)
    total_trials: int = Field(ge=0)
    passed_cases: int = Field(ge=0)
    error_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    all_pass_rate: float = Field(ge=0.0, le=1.0)
    mean_score: float = Field(ge=0.0, le=1.0)
    std_dev_score: float = Field(ge=0.0, allow_inf_nan=False)
    mean_latency_ms: float = Field(ge=0.0, allow_inf_nan=False)
    p50_latency_ms: float = Field(ge=0.0, allow_inf_nan=False)
    p95_latency_ms: float = Field(ge=0.0, allow_inf_nan=False)
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    estimated_cost_usd: float | None = Field(default=None, ge=0.0, allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_summary_invariants(self) -> AgentBenchmarkSummary:
        if self.total_tokens != self.prompt_tokens + self.completion_tokens:
            raise ValueError("total_tokens must equal prompt_tokens + completion_tokens")
        if self.passed_cases > self.total_trials:
            raise ValueError("passed_cases must not exceed total_trials")
        if self.error_count > self.total_trials:
            raise ValueError("error_count must not exceed total_trials")
        if self.passed_cases + self.error_count > self.total_trials:
            raise ValueError("passed_cases + error_count must not exceed total_trials")
        if self.p50_latency_ms > self.p95_latency_ms:
            raise ValueError("p50_latency_ms must not exceed p95_latency_ms")
        return self


class ComparisonReport(BaseModel):
    """Baseline-vs-candidate benchmark comparison and regression gate outcome."""

    model_config = _STRICT_MODEL_CONFIG

    baseline_id: str
    candidate_id: str
    dataset_match: bool
    evaluator_match: bool
    warnings: list[str] = Field(default_factory=list)
    metric_deltas: dict[str, Annotated[float, Field(allow_inf_nan=False)]] = Field(
        default_factory=dict
    )
    cases: dict[str, list[str]]
    regression_passed: bool

    @field_validator("cases")
    @classmethod
    def _validate_case_categories(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        if set(value.keys()) != _COMPARISON_CASE_KEYS:
            expected = ", ".join(sorted(_COMPARISON_CASE_KEYS))
            raise ValueError(f"cases must contain exactly these keys: {expected}")
        return value
