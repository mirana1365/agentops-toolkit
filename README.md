# AgentOps Toolkit

Lightweight, local-first, vendor-neutral Python (`3.11+`) toolkit for developing, running, evaluating, comparing, and monitoring AI agents across cloud and local model providers.

## Tech Stack

- **Runtime dependencies** (`pyproject.toml` / `uv.lock`): `pydantic>=2.9.0`, `httpx>=0.27.0`, `typer>=0.12.0`, and local SQLite via Python's stdlib `sqlite3`.
- **Optional `[api]` extra**: `fastapi>=0.115.0` and `uvicorn>=0.32.0` *(existing FastAPI adapter is frozen until Phase 5 per `ADR-005`)*.
- **Developer tooling**: `uv`, `pytest`, `pytest-cov`, `ruff`, and strict `mypy`.

> **Implementation status**: `agentops-toolkit` is migrating incrementally from its initial scaffold (`main`) to the MVP specification in [specs/001-mvp-toolkit/spec.md](specs/001-mvp-toolkit/spec.md) (`ADR-002`, Option B). Core runtime dependencies are declared and locked; migration of individual modules (`dataclasses` → Pydantic v2, `urllib.request` → HTTPX, `argparse` → Typer, SQLite migrations, reproducibility manifests) proceeds layer by layer.

## Current Capabilities (Implemented Today)

- **Unified provider interface**: `MockProvider`, `OpenAICompatibleProvider` (`/chat/completions`), and local `OllamaProvider` (`/api/chat`), registered via `ProviderRegistry`.
- **Instrumented agent execution**: `PromptAgent` and `AgentRunner` record latency, token usage, in-memory trace spans, metrics, structured JSON logs (key-based redaction), and persist runs.
- **Deterministic evaluation**: `ExactMatchEvaluator`, `ContainsEvaluator`, `RegexEvaluator`, `JsonValidEvaluator`, and `LatencyThresholdEvaluator` composed via `EvaluationSuite`.
- **Basic multi-provider benchmarking**: `BenchmarkRunner` executes shared JSON cases across providers and formats text or Markdown summary tables.
- **Local storage**: `InMemoryStore` for tests and `SQLiteStore` (parameterized SQL, WAL mode for file databases).
- **CLI & frozen optional API**: `argparse`-based `agentops` CLI (`run`, `eval`, `benchmark`, `runs`, `serve`) and a frozen optional FastAPI app (`agentops-toolkit[api]`).

## Planned MVP Capabilities (Not Yet Implemented)

Tracked in [specs/001-mvp-toolkit/tasks.md](specs/001-mvp-toolkit/tasks.md):

- Pydantic v2 domain/config validation with `.agentops.toml` precedence and `RunManifest` reproducibility records
- HTTPX transport with bounded retries, `Retry-After` handling, redirect blocking, response size caps, and loopback/SSRF guards
- Two-layer secret redaction (key + value scrubbing) and fail-closed `tool_calls` handling
- SQLite `PRAGMA user_version` forward-only migrations, `busy_timeout`, and immutable run storage
- Streaming JSONL datasets with canonical SHA-256 hashes, offline `replay`, baseline-vs-candidate `compare`, `runs {list,show,export,prune}`, `doctor`, and Typer CLI migration

## Quick Start

Requires Python `3.11+` and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --frozen --extra api --extra dev
```

For installing the core package (including the `agentops` CLI) without optional `[api]` or `[dev]` extras:

```bash
uv sync --frozen
```

Run the current CLI with the built-in mock provider:

```bash
uv run --no-sync agentops run --prompt "Summarize agent observability in one sentence." --provider mock
uv run --no-sync agentops benchmark --cases tests/fixtures/benchmark_cases.json --providers mock,mock-fast
uv run --no-sync agentops eval --dataset tests/fixtures/eval_dataset.json --provider mock
uv run --no-sync agentops runs --db agentops.db --limit 10
```

Run offline examples:

```bash
uv run --no-sync python examples/basic-agent/main.py
uv run --no-sync python examples/model-comparison/main.py
```

## Project Layout

```text
agentops-toolkit/
├── .github/                  # CI (uv-based, Python 3.11–3.14), release workflow, templates
├── .specify/memory/          # Project Constitution (v1.0.0)
├── specs/                    # Foundation snapshot (000) & MVP spec/plan/tasks (001)
├── docs/                     # Architecture, decisions (ADRs), getting started, providers, eval
├── examples/                 # Basic agent, model comparison, local Ollama model
├── src/agentops_toolkit/
│   ├── core/                 # Config, errors, models, protocols
│   ├── agents/               # BaseAgent, PromptAgent, AgentRunner
│   ├── providers/            # Provider base, HTTP helper, Mock, OpenAI-compat, Ollama, registry
│   ├── evaluation/           # Evaluators and EvaluationSuite
│   ├── benchmark/            # Benchmark cases, runner, and report formatters
│   ├── observability/        # Structured logging, metrics, tracing
│   ├── storage/              # InMemoryStore and SQLiteStore
│   ├── cli/                  # `agentops` CLI entrypoint
│   └── api/                  # Framework-agnostic AgentOpsService & frozen FastAPI app
├── tests/                    # Unit, integration, and JSON fixtures
├── scripts/                  # Local check scripts
├── pyproject.toml            # Package metadata, dependencies, tool configs
└── uv.lock                   # Locked dependency graph
```

## Documentation

- [Constitution](.specify/memory/constitution.md)
- [Decisions & ADRs](docs/decisions.md)
- [Architecture](docs/architecture.md)
- [MVP Specification](specs/001-mvp-toolkit/spec.md)
- [Getting Started](docs/getting-started.md)
- [Providers](docs/providers.md)
- [Evaluation](docs/evaluation.md)

## Development & Verification

```bash
uv lock --check
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest --cov=agentops_toolkit
```

Default `pytest` runs offline (`-m 'not live'`). No paid API keys or running Ollama daemon are required.

## License

MIT License. See [LICENSE](LICENSE).
