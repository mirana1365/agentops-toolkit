"""Thread-safe in-memory counters and timing observations."""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

MetricKey = tuple[str, tuple[tuple[str, str], ...]]


def _make_key(name: str, tags: Mapping[str, str] | None) -> MetricKey:
    tag_items = tuple(sorted(tags.items())) if tags is not None else ()
    return (name, tag_items)


@dataclass(frozen=True, slots=True)
class MetricSummary:
    """Summary statistics for observed metric values."""

    count: int
    total: float
    minimum: float
    maximum: float
    mean: float

    def to_dict(self) -> dict[str, int | float]:
        return {
            "count": self.count,
            "total": self.total,
            "min": self.minimum,
            "max": self.maximum,
            "mean": self.mean,
        }


class MetricsCollector:
    """Collects counter increments and distribution observations in memory."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[MetricKey, float] = {}
        self._observations: dict[MetricKey, list[float]] = {}

    def increment(
        self,
        name: str,
        value: float = 1.0,
        *,
        tags: Mapping[str, str] | None = None,
    ) -> None:
        """Increment a named counter by value."""
        key = _make_key(name, tags)
        with self._lock:
            self._counters[key] = self._counters.get(key, 0.0) + value

    def observe(
        self,
        name: str,
        value: float,
        *,
        tags: Mapping[str, str] | None = None,
    ) -> None:
        """Record a numeric observation (for example, latency in milliseconds)."""
        key = _make_key(name, tags)
        with self._lock:
            self._observations.setdefault(key, []).append(float(value))

    def get_counter(self, name: str, *, tags: Mapping[str, str] | None = None) -> float:
        """Return the current value of a counter, defaulting to 0.0."""
        key = _make_key(name, tags)
        with self._lock:
            return self._counters.get(key, 0.0)

    def summarize(
        self, name: str, *, tags: Mapping[str, str] | None = None
    ) -> MetricSummary | None:
        """Compute summary statistics for an observed metric, or None if missing."""
        key = _make_key(name, tags)
        with self._lock:
            values = list(self._observations.get(key, ()))
        if not values:
            return None
        total = sum(values)
        return MetricSummary(
            count=len(values),
            total=total,
            minimum=min(values),
            maximum=max(values),
            mean=total / len(values),
        )

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of all collected metrics."""
        with self._lock:
            counters = [
                {"name": name, "tags": dict(tag_items), "value": value}
                for (name, tag_items), value in sorted(self._counters.items())
            ]
            observations = []
            for (name, tag_items), values in sorted(self._observations.items()):
                total = sum(values)
                summary = MetricSummary(
                    count=len(values),
                    total=total,
                    minimum=min(values),
                    maximum=max(values),
                    mean=total / len(values),
                )
                observations.append(
                    {"name": name, "tags": dict(tag_items), "summary": summary.to_dict()}
                )
        return {"counters": counters, "observations": observations}
