# AgentOps Toolkit

Lightweight, dependency-free Python toolkit for running, evaluating, benchmarking, observing, and persisting AI agent workflows across cloud and local model providers.

## Features

- **Unified provider interface**: built-in `MockProvider`, `OpenAICompatibleProvider`, and local `OllamaProvider`, plus a `ProviderRegistry`.
- **Agent execution with instrumentation**: `PromptAgent` and `AgentRunner` emit spans, counters/timings, and persist run records automatically.
- **Deterministic evaluation**: exact match, substring, regex, JSON validity, and latency threshold evaluators composed via `EvaluationSuite`.
- **Model benchmarking**: run shared test cases across multiple providers and render summary tables or Markdown reports.
- **Pluggable storage**: `InMemoryStore` for tests and `SQLiteStore` (parameterized SQL, WAL mode) for local persistence.
- **CLI & optional API**: zero-dependency `agentops` CLI and an optional FastAPI HTTP service (`agentops-toolkit[api]`).

## Quick Start

```bash
pip install -e ".[api,dev]"
```

Run the CLI with the built-in mock provider:

```bash
agentops run --prompt "Summarize agent observability in one sentence." --provider mock
agentops benchmark --cases tests/fixtures/benchmark_cases.json --providers mock,mock-fast
```

Run an example:

```bash
python examples/basic-agent/main.py
python examples/model-comparison/main.py
```

## Project Layout

```text
agentops-toolkit/
├── .github/            # CI, release workflow, issue & PR templates
├── docs/               # Architecture, getting started, providers, evaluation
├── examples/           # Basic agent, model comparison, local model
├── src/agentops_toolkit/
│   ├── core/           # Models, config, errors, protocols
│   ├── agents/         # BaseAgent, PromptAgent, AgentRunner
│   ├── providers/      # Provider base, HTTP helper, Mock, OpenAI-compat, Ollama
│   ├── evaluation/     # Evaluators and EvaluationSuite
│   ├── benchmark/      # Benchmark cases, runner, and reports
│   ├── observability/  # Structured logging, metrics, tracing
│   ├── storage/        # RunStore, InMemoryStore, SQLiteStore
│   ├── cli/            # `agentops` CLI entrypoint
│   └── api/            # Service facade and optional FastAPI app
├── tests/              # Unit, integration, and JSON fixtures
└── scripts/            # Local verification and example runners
```

## Documentation

- [Getting Started](docs/getting-started.md)
- [Architecture](docs/architecture.md)
- [Providers](docs/providers.md)
- [Evaluation](docs/evaluation.md)

## Development

```bash
ruff check .
ruff format --check .
mypy
pytest
```

## License

MIT License. See [LICENSE](LICENSE).
