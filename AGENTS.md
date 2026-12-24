# AGENTS.md

Guidance for coding agents working in this repository.

## Project Overview

`agentops-toolkit` is a local-first, vendor-neutral Python `3.11+` toolkit for developing, running, evaluating, comparing, and monitoring AI agents across cloud and local model providers on modest hardware.

- **Packaging & dependencies**: `uv` with committed `uv.lock` and PEP 621 `pyproject.toml`.
- **Target runtime stack (Constitution v1.0.0)**: Pydantic v2 (`pydantic>=2.9.0`), HTTPX (`httpx>=0.27.0`), Typer (`typer>=0.12.0`), and local SQLite via stdlib `sqlite3`.
- **Optional extra (`[api]`)**: FastAPI and Uvicorn. Per `ADR-005`, `src/agentops_toolkit/api/app.py` is **frozen until Phase 5** — do not expand the HTTP API surface during MVP work.
- **Spec Kit workflow**: Maintained manually in `.specify/memory/constitution.md` and `specs/` (`ADR-009`). Do **not** run `specify init --here` unless a concrete compatibility or functionality issue requires it.

## Incremental Migration Status (`ADR-002`, Option B)

Core runtime packages (`pydantic`, `httpx`, `typer`) are declared in `pyproject.toml` and locked in `uv.lock`, **but existing `src/agentops_toolkit/` modules are migrated incrementally, one layer at a time**. Validate every layer independently (`ruff`, `mypy`, `pytest`) before advancing.

Do **not** instruct callers or tests to rely on planned modules or APIs until their corresponding task in `specs/001-mvp-toolkit/tasks.md` is implemented.

### Current Layout (Implemented Today)

- `src/agentops_toolkit/core/` — `config.py`, `errors.py`, `models.py` (currently frozen dataclasses), `protocols.py`
- `src/agentops_toolkit/agents/` — `base.py` (`BaseAgent`), `prompt_agent.py` (`PromptAgent`), `runner.py` (`AgentRunner`)
- `src/agentops_toolkit/providers/` — `base.py`, `http.py` (currently `urllib.request`), `mock.py` (`MockProvider`), `ollama.py`, `openai_compat.py`, `registry.py` (`ProviderRegistry`)
- `src/agentops_toolkit/evaluation/` — `evaluators.py` (5 built-in evaluators), `suite.py` (`EvaluationSuite`)
- `src/agentops_toolkit/benchmark/` — `__init__.py` (`BenchmarkCase`, `BenchmarkCaseResult`, `AgentBenchmarkSummary`, `BenchmarkReport`, `BenchmarkRunner`, text/Markdown formatters)
- `src/agentops_toolkit/observability/` — `logging.py`, `metrics.py`, `tracing.py`
- `src/agentops_toolkit/storage/` — `memory.py` (`InMemoryStore`), `sqlite.py` (`SQLiteStore`)
- `src/agentops_toolkit/cli/` — `main.py` (currently `argparse`: `run`, `eval`, `benchmark`, `runs`, `serve`)
- `src/agentops_toolkit/api/` — `service.py` (framework-agnostic `AgentOpsService`, currently also hosts `build_evaluator()`), `app.py` (frozen optional FastAPI `create_app()`)

### Planned Additions / Refactors (Not Yet Implemented)

- `core/security.py`, Pydantic v2 migration of `core/models.py` and `core/config.py`, `core/protocols.py` extensions
- `storage/migrations.py` (`PRAGMA user_version` migrations, `busy_timeout`, immutable `runs` replacing `INSERT OR REPLACE`)
- HTTPX transport migration in `providers/http.py`, `openai_compat.py`, `ollama.py`, plus `FakeProvider` alias in `providers/mock.py`
- `evaluation/registry.py` (extracting `build_evaluator()` out of `api/service.py`)
- `benchmark/dataset.py`, `benchmark/runner.py`, `benchmark/compare.py`, `benchmark/reports.py`
- Typer migration in `cli/main.py` (`compare`, `replay`, `runs {list,show,export,prune}`, `providers list`, `doctor`) and `tests/contract/`

## Commands

```bash
uv sync --frozen --extra api --extra dev
uv lock --check
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest --cov=agentops_toolkit
```

## Engineering & Security Rules

- Follow the approved Constitution (`.specify/memory/constitution.md`) and `docs/decisions.md`; never silently change architectural boundaries.
- Keep core modules vendor-neutral (no vendor-specific LLM SDKs in `core`, `agents`, `evaluation`, `benchmark`, `observability`, or `storage`).
- Keep `src/agentops_toolkit/api/service.py` framework-agnostic (no `typer`, `fastapi`, or `uvicorn` imports). Keep `api/app.py` frozen until Phase 5.
- Avoid eager imports of optional API dependencies (`fastapi`, `uvicorn`) — and remove the eager `agentops_toolkit.api` import from `cli/main.py` during `T022`.
- Maintain strict type annotations (`mypy` strict mode must pass for `src/agentops_toolkit`).
- Never log, persist, return, or commit secrets, API keys, bearer tokens, or `Authorization` headers.
- Validate outbound HTTP URLs (`http`/`https` only) and enforce explicit HTTP timeouts (response size limits and redirect controls are planned in `T012`; SSRF controls are planned in `T004`/`T012`).
- Keep autonomous external tool execution disabled by default until a safety-gated spec is approved.
- Always use parameterized SQL queries in `src/agentops_toolkit/storage/sqlite.py`.
- Prefer deterministic offline tests using `MockProvider` (planned `FakeProvider` alias) and injected HTTP transports; never require network access or paid API keys in default tests (`-m 'not live'`).
- Do not introduce heavy orchestration frameworks, ORMs, queues, microservices, or web dashboards during MVP phases.
- Update `docs/` and `tests/` alongside public behavior changes.
