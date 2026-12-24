"""Example targeting a local Ollama model server (requires Ollama running locally)."""

from __future__ import annotations

import os

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.core.config import ToolkitConfig
from agentops_toolkit.providers import OllamaProvider
from agentops_toolkit.storage import SQLiteStore


def main() -> None:
    config = ToolkitConfig.from_env()
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    provider = OllamaProvider(
        name="ollama-local",
        model=model,
        base_url=config.ollama_base_url,
        timeout_seconds=config.request_timeout_seconds,
    )
    agent = PromptAgent(
        name="local-assistant",
        provider=provider,
        system_prompt="Be concise and factual.",
    )
    runner = AgentRunner(store=SQLiteStore(config.db_path))
    run = runner.run(agent, "Give one tip for evaluating LLM agents.")
    print(f"Status: {run.status}")
    print(f"Output: {run.output if run.status == 'ok' else run.error}")


if __name__ == "__main__":
    main()
