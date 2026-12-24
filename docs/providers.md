# Providers

Every model backend implements the `ModelProvider` protocol in `agentops_toolkit.core.protocols` (or subclasses `BaseProvider` in `agentops_toolkit.providers.base`).

## Built-in Providers

### `MockProvider`

Deterministic provider for local development, tests, and CI:

```python
from agentops_toolkit.providers import MockProvider

provider = MockProvider(
    name="mock",
    model="mock-v1",
    responses={"ping": "pong"},
    default_response="fallback answer",
    latency_ms=1.5,
)
```

### `OpenAICompatibleProvider`

Works with OpenAI and compatible gateways (vLLM, LiteLLM, Azure-compatible proxies, LM Studio, etc.) via `/chat/completions`.

```python
import os
from agentops_toolkit.providers import OpenAICompatibleProvider

provider = OpenAICompatibleProvider(
    api_key=os.environ["OPENAI_API_KEY"],
    model="gpt-4o-mini",
    base_url="https://api.openai.com/v1",
    timeout_seconds=30.0,
)
```

### `OllamaProvider`

Connects to a local Ollama server via `/api/chat`:

```python
from agentops_toolkit.providers import OllamaProvider

provider = OllamaProvider(
    model="llama3.2",
    base_url="http://127.0.0.1:11434",
    timeout_seconds=60.0,
)
```

## Provider Registry

Use `ProviderRegistry` to register and retrieve named providers across runners, benchmarks, CLI, and API layers:

```python
from agentops_toolkit.providers import MockProvider, ProviderRegistry

registry = ProviderRegistry()
registry.register(MockProvider(name="baseline", model="mock-a"))
registry.register(MockProvider(name="candidate", model="mock-b"))
```

## Security Notes

- `providers/http.py` allows only `http` and `https` URL schemes.
- Every outbound HTTP request requires an explicit timeout.
- API keys are never written to logs, exceptions, traces, or storage records.
