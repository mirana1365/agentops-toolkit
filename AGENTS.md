# AGENTS.md

Guidance for coding agents working in this repository.

## Project Overview

`agentops-toolkit` is a Python 3.11+ toolkit for executing, evaluating, benchmarking, observing, and persisting AI agent runs across cloud and local model providers.

The core package uses only the Python standard library. FastAPI and Uvicorn are optional extras (`[api]`).

## Layout

- `src/agentops_toolkit/core/` — config, errors, models, and protocols
- `src/agentops_toolkit/agents/` — `BaseAgent`, `PromptAgent`, and `AgentRunner`
- `src/agentops_toolkit/providers/` — `ModelProvider`, HTTP helper, `MockProvider`, `OpenAICompatibleProvider`, `OllamaProvider`, and `ProviderRegistry`
- `src/agentops_toolkit/evaluation/` — `Evaluator` protocol/base, built-in evaluators, and `EvaluationSuite`
- `src/agentops_toolkit/benchmark/` — benchmark models, `BenchmarkRunner`, and report formatters
- `src/agentops_toolkit/observability/` — `Tracer`/`Span`, `MetricsCollector`, and structured JSON logging
- `src/agentops_toolkit/storage/` — `RunStore` interface, `InMemoryStore`, and `SQLiteStore`
- `src/agentops_toolkit/cli/` — `argparse`-based `agentops` CLI
- `src/agentops_toolkit/api/` — framework-agnostic `AgentOpsService` and optional FastAPI `create_app()`

## Commands

```bash
ruff check .
ruff format --check .
mypy
pytest
```

## Engineering Rules

- Keep core modules dependency-free (stdlib only) unless explicitly justified.
- Maintain strict type annotations (`mypy --strict` must pass for `src/agentops_toolkit`).
- Never log secrets, API keys, or `Authorization` headers.
- Always use parameterized SQL queries in `storage/sqlite.py`.
- Validate HTTP URL schemes (`http`/`https` only) and enforce explicit timeouts in `providers/http.py`.
- Prefer deterministic `MockProvider` and injected HTTP transports in unit tests so tests never require network access.
- Update `docs/` and `tests/` alongside public behavior changes.
