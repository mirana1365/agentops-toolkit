"""Base provider utilities."""

from __future__ import annotations

from abc import ABC, abstractmethod

from agentops_toolkit.core.models import ProviderRequest, ProviderResponse


class BaseProvider(ABC):
    """Abstract base class shared by built-in providers."""

    def __init__(self, *, name: str, default_model: str) -> None:
        if not name.strip():
            raise ValueError("provider name must not be empty")
        if not default_model.strip():
            raise ValueError("default_model must not be empty")
        self.name = name
        self.default_model = default_model

    def resolve_model(self, request: ProviderRequest) -> str:
        """Return the explicit request model or fall back to default_model."""
        return request.model or self.default_model

    @abstractmethod
    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Generate a normalized response for the given request."""
