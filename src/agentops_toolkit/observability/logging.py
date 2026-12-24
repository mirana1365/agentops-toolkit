"""Structured JSON logging with basic secret redaction."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from typing import Any, TextIO

from agentops_toolkit.core.models import utc_now_iso

_SENSITIVE_KEY_MARKERS = ("api_key", "apikey", "authorization", "password", "secret", "token")
_LEVEL_ORDER = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    # Keep token usage counts readable while redacting credential/auth token keys.
    if normalized in {"prompt_tokens", "completion_tokens", "total_tokens"}:
        return False
    return any(marker in normalized for marker in _SENSITIVE_KEY_MARKERS)


def redact_fields(fields: Mapping[str, Any]) -> dict[str, Any]:
    """Return a shallow-copied mapping with sensitive field values redacted."""
    sanitized: dict[str, Any] = {}
    for key, value in fields.items():
        if _is_sensitive_key(key):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, Mapping):
            sanitized[key] = redact_fields(value)
        else:
            sanitized[key] = value
    return sanitized


class StructuredLogger:
    """Writes newline-delimited JSON log records to a stream."""

    def __init__(
        self,
        *,
        name: str = "agentops_toolkit",
        level: str = "INFO",
        stream: TextIO | None = None,
    ) -> None:
        self.name = name
        normalized_level = level.upper()
        self.level = normalized_level if normalized_level in _LEVEL_ORDER else "INFO"
        self._stream = stream

    def log(self, level: str, event: str, **fields: Any) -> dict[str, Any] | None:
        """Emit a structured JSON log event if level meets the logger threshold."""
        normalized = level.upper()
        if _LEVEL_ORDER.get(normalized, 20) < _LEVEL_ORDER[self.level]:
            return None

        record: dict[str, Any] = {
            "timestamp": utc_now_iso(),
            "level": normalized,
            "logger": self.name,
            "event": event,
            **redact_fields(fields),
        }
        target = sys.stderr if self._stream is None else self._stream
        target.write(json.dumps(record, default=str) + "\n")
        target.flush()
        return record
