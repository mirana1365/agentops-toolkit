"""Error hierarchy for AgentOps Toolkit."""

from __future__ import annotations


class ToolkitError(Exception):
    """Base exception for all AgentOps Toolkit errors."""


class ConfigurationError(ToolkitError):
    """Raised when configuration values or URLs are invalid."""


class ValidationError(ToolkitError):
    """Raised when input data fails validation."""


class ProviderError(ToolkitError):
    """Raised when a model provider fails to fulfill a request."""


class AgentExecutionError(ToolkitError):
    """Raised when agent execution encounters an unrecoverable error."""


class StorageError(ToolkitError):
    """Raised when reading or writing persisted records fails."""


class NotFoundError(ToolkitError):
    """Raised when a requested provider, agent, or run cannot be found."""
