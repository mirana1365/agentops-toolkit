"""Typed runtime configuration with TOML, environment, and CLI precedence."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic import ValidationError as PydanticValidationError

from agentops_toolkit.core.errors import ConfigurationError
from agentops_toolkit.core.security import DEFAULT_MAX_OUTPUT_CHARS, scrub_text

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

DEFAULT_DB_PATH = "agentops.db"
DEFAULT_PROVIDER = "mock"
DEFAULT_LOG_LEVEL: LogLevel = "INFO"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MAX_RETRIES = 2
DEFAULT_BUSY_TIMEOUT_MS = 5_000
DEFAULT_MAX_RESPONSE_BYTES = 10_485_760

_STRICT_CONFIG = ConfigDict(extra="forbid", frozen=True, strict=True)
_PROHIBITED_TOML_KEY_MARKERS = ("api_key", "token", "password", "secret")
_BOOL_TRUE = frozenset({"1", "true", "yes", "on"})
_BOOL_FALSE = frozenset({"0", "false", "no", "off"})
_UNKNOWN_FIELD_LABEL = "unknown configuration key"
_INVALID_KEY_LABEL = "invalid configuration key"
_UNKNOWN_LOC_LABEL = "<unknown>"


def _format_validation_error(
    exc: PydanticValidationError,
    *,
    allowed_fields: Collection[str],
) -> str:
    """Format validation errors without echoing untrusted keys or raw input values."""
    parts: list[str] = []
    for err in exc.errors(include_input=False, include_url=False):
        err_type = err["type"]
        if err_type == "extra_forbidden":
            loc = _UNKNOWN_FIELD_LABEL
        elif err_type == "invalid_key":
            loc = _INVALID_KEY_LABEL
        else:
            loc = ".".join(
                item if type(item) is str and item in allowed_fields else _UNKNOWN_LOC_LABEL
                for item in err["loc"]
            )
        msg = scrub_text(err["msg"])
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(parts) or "Invalid configuration"


def _reject_secret_keys(data: Any, *, path: str = "") -> None:
    """Recursively reject prohibited literal secret keys in TOML configuration."""
    if isinstance(data, Mapping):
        for key, value in data.items():
            key_str = str(key)
            normalized = key_str.lower().replace("-", "_")
            dotted = f"{path}.{key_str}" if path else key_str
            is_exempt = path == "" and key_str == "api_key_env"
            if not is_exempt and any(
                marker in normalized for marker in _PROHIBITED_TOML_KEY_MARKERS
            ):
                raise ConfigurationError(
                    "Prohibited secret key in configuration file "
                    "(use 'api_key_env' to reference an environment variable name)"
                )
            _reject_secret_keys(value, path=dotted)
    elif isinstance(data, list):
        for index, item in enumerate(data):
            _reject_secret_keys(item, path=f"{path}[{index}]")


def _load_toml_file(path: Path, *, is_pyproject: bool) -> dict[str, Any]:
    """Read and validate a TOML configuration table safely using stdlib tomllib."""
    try:
        with path.open("rb") as handle:
            parsed = tomllib.load(handle)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigurationError(
            f"Malformed TOML configuration file: {scrub_text(str(path))}"
        ) from exc
    except OSError as exc:
        raise ConfigurationError(
            f"Failed to read configuration file {scrub_text(str(path))}: {type(exc).__name__}"
        ) from exc

    if is_pyproject:
        tool_section = parsed.get("tool")
        if tool_section is None:
            return {}
        if not isinstance(tool_section, dict):
            raise ConfigurationError("Invalid [tool] section in pyproject.toml: expected a table")
        agentops_section = tool_section.get("agentops")
        if agentops_section is None:
            return {}
        if not isinstance(agentops_section, dict):
            raise ConfigurationError(
                "Invalid [tool.agentops] section in pyproject.toml: expected a table"
            )
        table: dict[str, Any] = agentops_section
    else:
        table = parsed

    _reject_secret_keys(table)
    return _normalize_source_mapping(table)


def _discover_toml_data(
    *,
    config_path: str | Path | None,
    base_dir: Path,
) -> dict[str, Any]:
    """Resolve at most one TOML source: explicit path > .agentops.toml > pyproject.toml."""
    if config_path is not None:
        raw_path = Path(config_path)
        target = raw_path if raw_path.is_absolute() else base_dir / raw_path
        if not target.is_file():
            raise ConfigurationError(f"Configuration file not found: {scrub_text(str(target))}")
        return _load_toml_file(target, is_pyproject=target.name == "pyproject.toml")

    dot_config = base_dir / ".agentops.toml"
    if dot_config.is_file():
        return _load_toml_file(dot_config, is_pyproject=False)

    pyproject = base_dir / "pyproject.toml"
    if pyproject.is_file():
        return _load_toml_file(pyproject, is_pyproject=True)

    return {}


def _parse_bool_env(name: str, raw: str) -> bool:
    normalized = raw.strip().lower()
    if normalized in _BOOL_TRUE:
        return True
    if normalized in _BOOL_FALSE:
        return False
    raise ConfigurationError(f"Invalid boolean value for {name}")


def _parse_int_env(name: str, raw: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Invalid integer value for {name}") from exc


def _parse_float_env(name: str, raw: str) -> float:
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Invalid float value for {name}") from exc


def _normalize_source_mapping(mapping: Mapping[str, Any]) -> dict[str, Any]:
    normalized = dict(mapping)
    if "log_level" in normalized and isinstance(normalized["log_level"], str):
        normalized["log_level"] = normalized["log_level"].strip().upper()
    return normalized


def _parse_env(source: Mapping[str, str]) -> dict[str, Any]:
    """Extract and parse supported configuration environment variables."""
    data: dict[str, Any] = {}
    if "AGENTOPS_DB_PATH" in source:
        data["db_path"] = source["AGENTOPS_DB_PATH"]
    if "AGENTOPS_DEFAULT_PROVIDER" in source:
        data["default_provider"] = source["AGENTOPS_DEFAULT_PROVIDER"]
    if "AGENTOPS_LOG_LEVEL" in source:
        data["log_level"] = source["AGENTOPS_LOG_LEVEL"].strip().upper()
    if "AGENTOPS_TIMEOUT_SECONDS" in source:
        data["request_timeout_seconds"] = _parse_float_env(
            "AGENTOPS_TIMEOUT_SECONDS", source["AGENTOPS_TIMEOUT_SECONDS"]
        )
    if "OPENAI_BASE_URL" in source:
        data["openai_base_url"] = source["OPENAI_BASE_URL"]
    if "OLLAMA_BASE_URL" in source:
        data["ollama_base_url"] = source["OLLAMA_BASE_URL"]
    if "AGENTOPS_MAX_RETRIES" in source:
        data["max_retries"] = _parse_int_env("AGENTOPS_MAX_RETRIES", source["AGENTOPS_MAX_RETRIES"])
    if "AGENTOPS_ALLOW_INSECURE_HTTP" in source:
        data["allow_insecure_http"] = _parse_bool_env(
            "AGENTOPS_ALLOW_INSECURE_HTTP", source["AGENTOPS_ALLOW_INSECURE_HTTP"]
        )
    if "AGENTOPS_STRICT_NO_TOOLS" in source:
        data["strict_no_tools"] = _parse_bool_env(
            "AGENTOPS_STRICT_NO_TOOLS", source["AGENTOPS_STRICT_NO_TOOLS"]
        )
    if "AGENTOPS_BUSY_TIMEOUT_MS" in source:
        data["busy_timeout_ms"] = _parse_int_env(
            "AGENTOPS_BUSY_TIMEOUT_MS", source["AGENTOPS_BUSY_TIMEOUT_MS"]
        )
    if "AGENTOPS_MAX_RESPONSE_BYTES" in source:
        data["max_response_bytes"] = _parse_int_env(
            "AGENTOPS_MAX_RESPONSE_BYTES", source["AGENTOPS_MAX_RESPONSE_BYTES"]
        )
    if "AGENTOPS_MAX_OUTPUT_CHARS" in source:
        data["max_output_chars"] = _parse_int_env(
            "AGENTOPS_MAX_OUTPUT_CHARS", source["AGENTOPS_MAX_OUTPUT_CHARS"]
        )
    return data


class ToolkitConfig(BaseModel):
    """Strict, immutable configuration values for running AgentOps Toolkit components."""

    model_config = _STRICT_CONFIG

    db_path: str = DEFAULT_DB_PATH
    default_provider: str = DEFAULT_PROVIDER
    log_level: LogLevel = DEFAULT_LOG_LEVEL
    request_timeout_seconds: float = Field(
        default=DEFAULT_TIMEOUT_SECONDS, gt=0.0, allow_inf_nan=False
    )
    openai_base_url: str = DEFAULT_OPENAI_BASE_URL
    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    api_key_env: str | None = None
    max_retries: int = Field(default=DEFAULT_MAX_RETRIES, ge=0, le=5)
    allow_insecure_http: bool = False
    strict_no_tools: bool = False
    busy_timeout_ms: int = Field(default=DEFAULT_BUSY_TIMEOUT_MS, gt=0)
    max_response_bytes: int = Field(default=DEFAULT_MAX_RESPONSE_BYTES, gt=0)
    max_output_chars: int = Field(default=DEFAULT_MAX_OUTPUT_CHARS, ge=0)

    @field_validator("db_path", "default_provider", "openai_base_url", "ollama_base_url")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty or whitespace-only")
        return value

    @field_validator("api_key_env")
    @classmethod
    def _validate_api_key_env(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("must not be empty or whitespace-only when provided")
        return value

    @classmethod
    def _build_from_mapping(cls, data: Mapping[str, Any]) -> ToolkitConfig:
        try:
            return cls.model_validate(dict(data))
        except PydanticValidationError as exc:
            raise ConfigurationError(
                _format_validation_error(exc, allowed_fields=cls.model_fields)
            ) from exc

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> ToolkitConfig:
        """Build a configuration instance from environment variables and defaults only."""
        source = os.environ if env is None else env
        return cls._build_from_mapping(_parse_env(source))

    @classmethod
    def load(
        cls,
        *,
        cli_overrides: Mapping[str, Any] | None = None,
        env: Mapping[str, str] | None = None,
        config_path: str | Path | None = None,
        cwd: str | Path | None = None,
    ) -> ToolkitConfig:
        """Load configuration with precedence: CLI > environment > TOML > defaults."""
        base_dir = Path.cwd() if cwd is None else Path(cwd)
        toml_data = _discover_toml_data(config_path=config_path, base_dir=base_dir)
        env_data = _parse_env(os.environ if env is None else env)
        cli_data = (
            _normalize_source_mapping(
                {key: value for key, value in cli_overrides.items() if value is not None}
            )
            if cli_overrides is not None
            else {}
        )
        merged = {**toml_data, **env_data, **cli_data}
        return cls._build_from_mapping(merged)
