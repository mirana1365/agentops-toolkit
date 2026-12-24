"""Single-turn prompted agent."""

from __future__ import annotations

from typing import Any

from agentops_toolkit.agents.base import BaseAgent
from agentops_toolkit.core.models import Message, ProviderRequest, ProviderResponse
from agentops_toolkit.core.protocols import ModelProvider


class PromptAgent(BaseAgent):
    """Simple agent combining an optional system prompt with a user prompt."""

    def __init__(
        self,
        *,
        name: str,
        provider: ModelProvider,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> None:
        super().__init__(name=name, provider=provider)
        self.system_prompt = system_prompt
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def invoke(self, prompt: str, *, metadata: dict[str, Any] | None = None) -> ProviderResponse:
        messages: list[Message] = []
        if self.system_prompt:
            messages.append(Message(role="system", content=self.system_prompt))
        messages.append(Message(role="user", content=prompt))

        request = ProviderRequest(
            messages=tuple(messages),
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            metadata=dict(metadata) if metadata is not None else {},
        )
        return self.provider.generate(request)
