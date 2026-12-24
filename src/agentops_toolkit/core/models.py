"""Core immutable domain models shared across toolkit layers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]
RunStatus = Literal["ok", "error"]


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(tz=UTC).isoformat()


@dataclass(frozen=True, slots=True)
class Message:
    """A single chat message passed to or returned from a model provider."""

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Token consumption reported by a model provider."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def to_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TokenUsage:
        return cls(
            prompt_tokens=int(data.get("prompt_tokens", 0)),
            completion_tokens=int(data.get("completion_tokens", 0)),
        )


@dataclass(frozen=True, slots=True)
class ProviderRequest:
    """Normalized request passed to a model provider."""

    messages: tuple[Message, ...]
    model: str | None = None
    temperature: float = 0.0
    max_tokens: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    """Normalized response returned by a model provider."""

    content: str
    model: str
    provider: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    latency_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentRun:
    """Recorded execution of an agent invocation."""

    run_id: str
    agent_name: str
    provider_name: str
    model: str
    prompt: str
    output: str
    latency_ms: float
    usage: TokenUsage
    status: RunStatus
    error: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    trace_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "agent_name": self.agent_name,
            "provider_name": self.provider_name,
            "model": self.model,
            "prompt": self.prompt,
            "output": self.output,
            "latency_ms": self.latency_ms,
            "usage": self.usage.to_dict(),
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at,
            "trace_id": self.trace_id,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AgentRun:
        raw_status = data.get("status", "ok")
        status: RunStatus = "error" if raw_status == "error" else "ok"
        raw_usage = data.get("usage")
        usage = TokenUsage.from_dict(raw_usage) if isinstance(raw_usage, dict) else TokenUsage()
        raw_metadata = data.get("metadata")
        metadata = dict(raw_metadata) if isinstance(raw_metadata, dict) else {}
        return cls(
            run_id=str(data["run_id"]),
            agent_name=str(data["agent_name"]),
            provider_name=str(data["provider_name"]),
            model=str(data["model"]),
            prompt=str(data["prompt"]),
            output=str(data["output"]),
            latency_ms=float(data["latency_ms"]),
            usage=usage,
            status=status,
            error=str(data["error"]) if data.get("error") is not None else None,
            created_at=str(data.get("created_at", utc_now_iso())),
            trace_id=str(data["trace_id"]) if data.get("trace_id") is not None else None,
            metadata=metadata,
        )


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    """Result emitted by a single evaluator on an agent run."""

    evaluator: str
    passed: bool
    score: float
    reason: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluator": self.evaluator,
            "passed": self.passed,
            "score": self.score,
            "reason": self.reason,
            "details": self.details,
        }


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    """Aggregated outcome of running an evaluation suite on a single run."""

    run_id: str
    results: tuple[EvaluationResult, ...]
    passed: bool
    average_score: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "results": [item.to_dict() for item in self.results],
            "passed": self.passed,
            "average_score": self.average_score,
        }
