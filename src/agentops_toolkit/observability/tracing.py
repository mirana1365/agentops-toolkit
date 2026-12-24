"""Lightweight in-memory tracing spans."""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Span:
    """Represents a timed unit of work."""

    name: str
    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    start_time_ns: int = field(default_factory=time.time_ns)
    end_time_ns: int | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    error: str | None = None

    @property
    def duration_ms(self) -> float:
        """Return span duration in milliseconds."""
        end = time.time_ns() if self.end_time_ns is None else self.end_time_ns
        return (end - self.start_time_ns) / 1_000_000.0

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def set_error(self, message: str) -> None:
        self.status = "error"
        self.error = message

    def finish(self) -> None:
        if self.end_time_ns is None:
            self.end_time_ns = time.time_ns()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "duration_ms": self.duration_ms,
            "attributes": dict(self.attributes),
            "status": self.status,
            "error": self.error,
        }


class Tracer:
    """Collects completed Span records in memory."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._spans: list[Span] = []

    @contextmanager
    def span(
        self,
        name: str,
        *,
        trace_id: str | None = None,
        parent_span_id: str | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> Iterator[Span]:
        """Record a span around a block of code."""
        current = Span(
            name=name,
            trace_id=trace_id or uuid.uuid4().hex,
            span_id=uuid.uuid4().hex[:16],
            parent_span_id=parent_span_id,
            attributes=dict(attributes) if attributes is not None else {},
        )
        try:
            yield current
        except Exception as exc:
            current.set_error(f"{type(exc).__name__}: {exc}")
            raise
        finally:
            current.finish()
            with self._lock:
                self._spans.append(current)

    def spans(self) -> list[Span]:
        """Return a snapshot list of recorded spans."""
        with self._lock:
            return list(self._spans)

    def clear(self) -> None:
        """Remove all recorded spans."""
        with self._lock:
            self._spans.clear()
