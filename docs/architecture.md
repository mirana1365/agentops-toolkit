# Architecture

`agentops-toolkit` is a local-first, vendor-neutral Python `3.11+` toolkit that separates agent orchestration, model providers, evaluation, benchmarking, observability, persistence, and CLI/API interfaces behind small typed boundaries.

- **Governing policy**: [Constitution v1.0.0](../.specify/memory/constitution.md)
- **Accepted decisions**: [docs/decisions.md](decisions.md) (`ADR-002` incremental migration, `ADR-003` `uv`/`uv.lock`, `ADR-005` frozen FastAPI app, `ADR-009` manual Spec Kit layout)
- **Target blueprint**: [specs/001-mvp-toolkit/plan.md](../specs/001-mvp-toolkit/plan.md) §1

## Layered Dependency Direction

Target module dependencies (aligned with [plan.md](../specs/001-mvp-toolkit/plan.md) §8):

- `cli` → `api.service`, `core` *(currently also eagerly imports `agentops_toolkit.api`, removed in `T022`; never imports `fastapi`/`uvicorn`)*
- `api.app` *(optional `[api]` extra, frozen until Phase 5)* → `api.service`, `core` *(and `benchmark.BenchmarkCase` today)*
- `api.service` *(framework-agnostic facade)* → `benchmark`, `evaluation`, `agents`, `providers`, `storage`, `observability`, `core`
- `benchmark` → `agents`, `evaluation`, `core` *(plus `storage` per `plan.md` §8)*
- `agents` → `observability`, `core` *(plus `storage` per `plan.md` §8)*
- `evaluation` → `core` only
- `providers` → `core` only
- `observability` → `core` only
- `storage` → `core` only

Core modules (`core`, `agents`, `evaluation`, `benchmark`, `observability`, `storage`) do not depend on vendor-specific LLM SDKs, `typer`, `fastapi`, or `uvicorn`.

## Technology Stack (Target vs. Current)

Package management uses `uv`, `pyproject.toml`, and committed `uv.lock`. Core runtime dependencies declared in `pyproject.toml` are `pydantic>=2.9.0`, `httpx>=0.27.0`, and `typer>=0.12.0`, with local persistence on stdlib `sqlite3`.

Per **`ADR-002` (Option B — incremental migration)**, modules migrate one layer at a time with independent validation (`ruff`, `mypy`, `pytest`) after each layer:

| Layer | Implemented Today (`src/agentops_toolkit/`) | Planned Target (`plan.md` §1) |
| --- | --- | --- |
| `core` | `config.py`, `errors.py`, `models.py` (frozen dataclasses: `Message`, `TokenUsage`, `ProviderRequest`, `ProviderResponse`, `AgentRun`, `EvaluationResult`, `EvaluationReport`), `protocols.py` (`ModelProvider`, `Evaluator`, `RunStore`) | Migrate `models.py` and `config.py` to Pydantic v2 (strict validation, TOML precedence, `RunManifest`, `DatasetCase`, `ComparisonReport`); add `core/security.py`; expand error taxonomy and protocols |
| `providers` | `base.py`, `http.py` (`urllib.request`, scheme check + explicit timeout), `mock.py` (`MockProvider`), `openai_compat.py` (`/chat/completions`), `ollama.py` (`/api/chat`), `registry.py` (`ProviderRegistry`) | Migrate `http.py`, `openai_compat.py`, `ollama.py` to HTTPX (`follow_redirects=False`, byte cap, retry/backoff, `MockTransport`); add `ProviderCapabilities` and `FakeProvider` alias |
| `agents` | `base.py` (`BaseAgent`), `prompt_agent.py` (`PromptAgent`), `runner.py` (`AgentRunner`) | Message-list invocation, resolved model tracking, `content_mode`, `strict_no_tools`, child spans, graceful `SIGINT` flush |
| `evaluation` | `evaluators.py` (`ExactMatchEvaluator`, `ContainsEvaluator`, `RegexEvaluator`, `JsonValidEvaluator`, `LatencyThresholdEvaluator`), `suite.py` (`EvaluationSuite`) | Add evaluator `version`/`config`, error-run guard, regex bounds; extract `build_evaluator()` from `api/service.py` into planned `evaluation/registry.py` |
| `benchmark` | `__init__.py` (`BenchmarkCase`, `BenchmarkCaseResult`, `AgentBenchmarkSummary`, `BenchmarkReport`, `load_benchmark_cases`, `BenchmarkRunner`, text/Markdown formatters) | Split into planned `dataset.py` (JSON + streaming JSONL, `dataset_sha256`), `runner.py` (`RunManifest`, repeats/variance, resolved model fix), `compare.py`, and `reports.py` (text, Markdown, JSON, CSV w/ escaping) |
| `observability` | `logging.py` (`StructuredLogger`, key-based redaction), `metrics.py` (`MetricsCollector`), `tracing.py` (`Tracer`, `Span`) | Schema `v1.0`, correlation IDs, `stderr`-only logs, value-level secret scrubbing via planned `core/security.py`, optional span persistence |
| `storage` | `memory.py` (`InMemoryStore`), `sqlite.py` (`SQLiteStore`, parameterized SQL, WAL for file DBs) | Add planned `storage/migrations.py` (`PRAGMA user_version`), `busy_timeout`, immutable `runs`/`manifests` (replacing `INSERT OR REPLACE`), `benchmarks`/`spans`, `prune`/`export` |
| `api` | `service.py` (`AgentOpsService`, currently also hosts `build_evaluator()`), `app.py` (optional FastAPI `create_app()`) | Extend `service.py` as primary framework-agnostic facade (adding `compare`, `replay`, `doctor`, `prune`, `export`); **`api/app.py` remains frozen until Phase 5 (`ADR-005`)** |
| `cli` | `main.py` (`argparse`: `run`, `eval`, `benchmark`, `runs`, `serve`; eagerly imports `agentops_toolkit.api`, though not `fastapi`/`uvicorn`) | Migrate to Typer (`run`, `eval`, `benchmark`, `compare`, `replay`, `runs {list,show,export,prune}`, `providers list`, `doctor`), exit codes `0`–`5`, remove eager `api` import |

## Key Boundaries & Design Principles

- **Vendor neutrality**: Provider-specific wire formats stay inside `src/agentops_toolkit/providers/`; core orchestration uses `ModelProvider` and normalized models.
- **Framework-agnostic service boundary**: `api/service.py` owns use-case coordination so CLI and any future optional interface share one path without importing UI/CLI/web frameworks.
- **Frozen optional FastAPI interface (`ADR-005`)**: `src/agentops_toolkit/api/app.py` is kept only as a frozen `[api]` extra until Phase 5. No new HTTP endpoints or dashboard assets are added during MVP phases.
- **Offline testability**: Default tests (`pytest`, `-m 'not live'`) run deterministically offline with `MockProvider` (planned `FakeProvider`) and injected HTTP transports.
- **Security by design**: Parameterized SQL only, URL scheme and explicit timeout checks today, centralized secret scrubbing/SSRF/redirect/response-size bounds planned in `core/security.py` and `providers/http.py`, and autonomous external tool execution disabled by default.
- **Modest hardware**: Single-process local execution, SQLite persistence, sequential benchmark defaults, bounded responses, and no mandatory containers, GPUs, message brokers, or ORMs.
