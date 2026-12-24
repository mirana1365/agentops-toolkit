"""Typed runtime configuration helpers."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from agentops_toolkit.core.errors import ConfigurationError


@dataclass(frozen=True, slots=True)
class ToolkitConfig:
    """Configuration values for running AgentOps Toolkit components."""

    db_path: str = "agentops.db"
    default_provider: str = "mock"
    log_level: str = "INFO"
    request_timeout_seconds: float = 30.0
    openai_base_url: str = "https://api.openai.com/v1"
    ollama_base_url: str = "http://127.0.0.1:11434"

    def __post_init__(self) -> None:
        if self.request_timeout_seconds <= 0:
            raise ConfigurationError("request_timeout_seconds must be positive")
        if not self.db_path.strip():
            raise ConfigurationError("db_path must not be empty")
        if not self.default_provider.strip():
            raise ConfigurationError("default_provider must not be empty")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> ToolkitConfig:
        """Build a configuration instance from environment variables."""
        source = os.environ if env is None else env
        raw_timeout = source.get("AGENTOPS_TIMEOUT_SECONDS", "30.0")
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise ConfigurationError(
                f"Invalid AGENTOPS_TIMEOUT_SECONDS value: {raw_timeout!r}"
            ) from exc

        return cls(
            db_path=source.get("AGENTOPS_DB_PATH", "agentops.db"),
            default_provider=source.get("AGENTOPS_DEFAULT_PROVIDER", "mock"),
            log_level=source.get("AGENTOPS_LOG_LEVEL", "INFO"),
            request_timeout_seconds=timeout,
            openai_base_url=source.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            ollama_base_url=source.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        )
