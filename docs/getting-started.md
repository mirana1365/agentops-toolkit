# Getting Started

## Requirements

- Python 3.11 or newer
- Optional: `fastapi` and `uvicorn` for the HTTP API (`[api]` extra)

## Installation

From the repository root:

```bash
pip install -e .
```

With API and developer tools:

```bash
pip install -e ".[api,dev]"
```

With `uv`:

```bash
uv venv
uv pip install -e ".[api,dev]"
```

## Run Your First Agent

```python
from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.providers import MockProvider
from agentops_toolkit.storage import SQLiteStore

provider = MockProvider(
    name="mock-demo",
    model="mock-1",
    default_response="Agent observability tracks traces, metrics, and evaluations.",
)
agent = PromptAgent(name="assistant", provider=provider, system_prompt="Be concise.")
store = SQLiteStore("agentops.db")
runner = AgentRunner(store=store)

run = runner.run(agent, "What is agent observability?")
print(run.output)
print(f"Latency: {run.latency_ms:.2f} ms | Run ID: {run.run_id}")
```

## Using the CLI

```bash
agentops run --prompt "Hello world" --provider mock
agentops eval --dataset tests/fixtures/eval_dataset.json --provider mock
agentops benchmark --cases tests/fixtures/benchmark_cases.json --providers mock,mock-fast
agentops runs --db agentops.db --limit 10
```

## Running the API Server

If installed with the `[api]` extra:

```bash
agentops serve --host 127.0.0.1 --port 8000 --db agentops.db
```

Endpoints:
- `GET /health`
- `GET /providers`
- `POST /runs`
- `GET /runs`
- `GET /runs/{run_id}`
- `POST /evaluations`
- `POST /benchmarks`

## Next Steps

- Read [Providers](providers.md) to configure OpenAI-compatible or local Ollama models.
- Read [Evaluation](evaluation.md) to build custom evaluators and suites.
- Read [Architecture](architecture.md) for module responsibilities.
