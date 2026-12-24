"""Base agent interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from agentops_toolkit.core.models import ProviderResponse
from agentops_toolkit.core.protocols import ModelProvider


class BaseAgent(ABC):
    """Abstract base class for agents executed by AgentRunner."""

    def __init__(self, *, name: str, provider: ModelProvider) -> None:
        if not name.strip():
            raise ValueError("agent name must not be empty")
        self.name = name
        self.provider = provider

    @abstractmethod
    def invoke(self, prompt: str, *, metadata: dict[str, Any] | None = None) -> ProviderResponse:
        """Invoke the agent on a single user prompt and return the provider response."""
