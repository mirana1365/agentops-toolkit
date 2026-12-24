"""Registry mapping provider names to ModelProvider instances."""

from __future__ import annotations

from agentops_toolkit.core.errors import NotFoundError, ValidationError
from agentops_toolkit.core.protocols import ModelProvider


class ProviderRegistry:
    """In-memory registry for looking up configured model providers."""

    def __init__(self) -> None:
        self._providers: dict[str, ModelProvider] = {}

    def register(self, provider: ModelProvider, *, replace: bool = False) -> None:
        """Register a provider under its `name` attribute."""
        if not replace and provider.name in self._providers:
            raise ValidationError(f"Provider {provider.name!r} is already registered")
        self._providers[provider.name] = provider

    def get(self, name: str) -> ModelProvider:
        """Fetch a registered provider or raise NotFoundError."""
        provider = self._providers.get(name)
        if provider is None:
            raise NotFoundError(f"Unknown provider: {name!r}")
        return provider

    def names(self) -> list[str]:
        """Return sorted names of registered providers."""
        return sorted(self._providers)

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._providers
