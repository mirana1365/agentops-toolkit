"""Error hierarchy for AgentOps Toolkit."""

from __future__ import annotations

from typing import ClassVar


class ToolkitError(Exception):
    """Base exception for all AgentOps Toolkit errors."""

    default_code: ClassVar[str] = "TOOLKIT_ERROR"
    default_retryable: ClassVar[bool] = False
    code: str
    retryable: bool

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.code = self.default_code if code is None else code
        self.retryable = self.default_retryable if retryable is None else retryable


class ConfigurationError(ToolkitError):
    """Raised when configuration values or URLs are invalid."""

    default_code: ClassVar[str] = "CONFIG_ERROR"
    default_retryable: ClassVar[bool] = False


class ValidationError(ToolkitError):
    """Raised when input data fails validation."""

    default_code: ClassVar[str] = "VALIDATION_ERROR"
    default_retryable: ClassVar[bool] = False


class PolicyError(ToolkitError):
    """Raised when an operation violates a safety or security policy."""

    default_code: ClassVar[str] = "POLICY_ERROR"
    default_retryable: ClassVar[bool] = False


class NotFoundError(ToolkitError):
    """Raised when a requested provider, agent, or run cannot be found."""

    default_code: ClassVar[str] = "NOT_FOUND"
    default_retryable: ClassVar[bool] = False


class StorageError(ToolkitError):
    """Raised when reading or writing persisted records fails."""

    default_code: ClassVar[str] = "STORAGE_ERROR"
    default_retryable: ClassVar[bool] = False


class AgentExecutionError(ToolkitError):
    """Raised when agent execution encounters an unrecoverable error."""

    default_code: ClassVar[str] = "AGENT_EXECUTION_ERROR"
    default_retryable: ClassVar[bool] = False


class ProviderError(ToolkitError):
    """Raised when a model provider fails to fulfill a request."""

    default_code: ClassVar[str] = "PROVIDER_ERROR"
    default_retryable: ClassVar[bool] = False


class ProviderAuthError(ProviderError):
    """Raised when provider authentication or authorization fails."""

    default_code: ClassVar[str] = "PROVIDER_AUTH"
    default_retryable: ClassVar[bool] = False


class ProviderRateLimitError(ProviderError):
    """Raised when a provider rejects a request due to rate limiting."""

    default_code: ClassVar[str] = "PROVIDER_RATE_LIMIT"
    default_retryable: ClassVar[bool] = True


class ProviderServerError(ProviderError):
    """Raised when a provider returns a server-side HTTP error."""

    default_code: ClassVar[str] = "PROVIDER_SERVER"
    default_retryable: ClassVar[bool] = False


class ProviderTimeoutError(ProviderError):
    """Raised when a provider request times out."""

    default_code: ClassVar[str] = "PROVIDER_TIMEOUT"
    default_retryable: ClassVar[bool] = True


class ProviderConnectionError(ProviderError):
    """Raised when connecting to a provider fails."""

    default_code: ClassVar[str] = "PROVIDER_CONNECTION"
    default_retryable: ClassVar[bool] = True


class ProviderBadRequestError(ProviderError):
    """Raised when a provider rejects a malformed or unsupported request."""

    default_code: ClassVar[str] = "PROVIDER_BAD_REQUEST"
    default_retryable: ClassVar[bool] = False


class ProviderResponseError(ProviderError):
    """Raised when a provider response cannot be parsed or validated."""

    default_code: ClassVar[str] = "PROVIDER_RESPONSE"
    default_retryable: ClassVar[bool] = False
