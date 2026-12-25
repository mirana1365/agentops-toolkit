# Implementation Plan: AgentOps Toolkit MVP (`001-mvp-toolkit`)

- **Branch**: `001-mvp-toolkit` *(proposed; not created yet)*
- **Date**: 2026-12-25
- **Spec**: [`specs/001-mvp-toolkit/spec.md`](spec.md)
- **Constitution**: [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md) (`Approved v1.0.0`)
- **Decisions Log**: [`docs/decisions.md`](../../docs/decisions.md)
- **Implementation Status**: **Phase 0 complete; Phase 1 in progress** — `T001` (`b6d72a2`, CI pin `5576cd6`) and `T002` (`3c29f14`) are complete, pushed, and CI-verified on Python `3.11–3.14`. `T003` (`core/errors.py`), `T004` (`core/security.py`), and `T005` (`core/models.py`) are complete and committed (`db4bbdb`, governance `18a389a`). `T006` (`core/config.py`, `core/__init__.py`, `tests/unit/test_core.py`, `tests/unit/test_config.py`) is complete, uncommitted, and locally validated (`334 passed`, `ruff check`/`format`, `mypy --strict src` across 34 source files, `git diff --check`; passed independent implementation and security audits; no remote CI run claimed for `T006`). `T007`–`T024` (including `T004` caller integration in `T008`, `T012`, `T016`, `T019` and `T005` deferred migration items in `T011`, `T013`–`T016`, `T017`, `T019`) have not started. Sections below preserve the original planning baseline against commit `e968f8c`.

## Summary

Deliver a small, maintainable, local-first MVP of **AgentOps Toolkit** on Python `3.11+` using `uv` (with `uv.lock`), **Pydantic v2**, **HTTPX**, **Typer**, and stdlib **SQLite**. The plan migrates and hardens the existing `e968f8c` scaffold without duplicating working boilerplate, enforces strict vendor neutrality and fail-closed security (zero autonomous tool execution, two-layer secret redaction, SSRF/redirect/size bounds), introduces reproducible `RunManifest`s, `compare`, offline `replay`, `runs prune/export`, and `doctor`, and keeps the existing optional FastAPI interface frozen until post-MVP.

## Technical Context

- **Language / Version**: Python `3.11+` (CI matrix `3.11`, `3.12`, `3.13`, `3.14`)
- **Primary Dependencies (core)**: `pydantic>=2.9`, `httpx>=0.27`, `typer>=0.12` (+ transitive deps; stdlib `sqlite3`, `tomllib`, `hashlib`, `csv`, `re`, `json`)
- **Optional Extras**: `[api]` (`fastapi`, `uvicorn` — frozen in MVP, zero new features), `[dev]` (`pytest`, `pytest-cov`, `ruff`, `mypy`)
- **Package / Env Manager**: `uv` with committed `uv.lock` (PEP 621 `pyproject.toml` preserved for `pip install` users)
- **Storage**: Local SQLite (`sqlite3`, WAL mode, `busy_timeout=5000 ms`, `PRAGMA user_version` forward-only migrations)
- **Testing**: `pytest` (offline by default via `FakeProvider` & `httpx.MockTransport`; opt-in `@pytest.mark.live`)
- **Target Platform**: Windows, Linux, macOS; modest hardware (2 CPU, 4 GB RAM, no GPU, no Docker)
- **Project Type**: Single Python package (`src/` layout) exposing library SDK + `agentops` CLI
- **Performance & Footprint Targets**: CLI `--help` `< 500 ms`; 100-case JSONL benchmark RSS `< 100 MiB`; offline test suite `< 10 s`; telemetry overhead `< 2 ms` median/run
- **Non-Applicable Tooling**: `modern-web-guidance-plugin` is intentionally unused (MVP excludes web dashboards and frontend toolchains; plugin excludes Python/CLI/SQL/backend work)

## Constitution Check

| Gate | Status | Notes |
| --- | --- | --- |
| Core vendor neutrality | PASS | `core`, `agents`, `evaluation`, `benchmark`, `observability`, `storage` import zero vendor SDKs or HTTP wire logic |
| Common provider contract | PASS | `ModelProvider` protocol shared by `OpenAICompatibleProvider`, `OllamaProvider`, `FakeProvider` |
| Independent offline agent tests | PASS | `FakeProvider` + `httpx.MockTransport` injected in all unit/contract/integration tests |
| Reproducible evaluations | PASS | Immutable `RunManifest` + canonical `dataset_sha256` + offline `replay` |
| Secret hygiene | PASS | Centralized `core/security.py` handles key + value scrubbing, URL sanitization, config secret rejection |
| External tool safety | PASS | Zero tool executor in MVP; `tool_calls` never invoked (`PolicyError` in strict mode) |
| No unnecessary frameworks / microservices | PASS | Single package, 3 runtime deps, stdlib SQLite, no ORM/queue/broker |
| Modest hardware | PASS | Sequential default (`concurrency=1`), JSONL streaming, payload caps, `runs prune` |
| No premature dashboard | PASS | CLI + library only; `api/app.py` frozen and never eagerly imported |
| Tests & docs per feature | PASS | Every task in `tasks.md` defines required tests and DoD |

---

## 1. Package Architecture

Existing commit `e968f8c` is classified per file to prevent duplicating working code:

```text
agentops-toolkit/
├── .specify/memory/constitution.md          # [REUSE] Approved v1.0.0
├── specs/001-mvp-toolkit/                   # [REUSE/NEW] spec.md, plan.md, tasks.md, checklists/
├── docs/
│   ├── decisions.md                         # [REUSE/EXTEND] ADRs & open decisions
│   ├── architecture.md                      # [FIX] Remove BenchmarkResult drift, update stack
│   ├── getting-started.md                   # [EXTEND] uv + CLI commands + doctor
│   ├── providers.md                         # [EXTEND] HTTPX policy, retries, dialects
│   └── evaluation.md                        # [EXTEND] Manifests, replay, compare, escaping
├── .github/                                 # [REUSE] templates & release.yml; [MIGRATE] ci.yml -> uv sync --frozen
├── scripts/check.{ps1,sh}                   # [REUSE] Local verification scripts
├── examples/                                # [EXTEND] basic-agent, model-comparison, local-model (sync imports)
├── pyproject.toml                           # [MIGRATE] Add pydantic, httpx, typer; add [project.urls]
├── uv.lock                                  # [NEW] Committed lockfile for reproducible installs
├── AGENTS.md / README.md / CHANGELOG.md     # [FIX/EXTEND] Sync with Constitution v1.0.0
├── LICENSE / CODE_OF_CONDUCT.md / CONTRIBUTING.md / .gitignore / .pre-commit-config.yaml  # [REUSE]
├── src/agentops_toolkit/
│   ├── __init__.py                          # [REUSE] Version export
│   ├── py.typed                             # [REUSE] PEP 561 marker
│   ├── core/
│   │   ├── __init__.py                      # [EXTEND] Re-exports
│   │   ├── errors.py                        # [EXTEND] error_code, retryable, PolicyError, Provider*Error
│   │   ├── security.py                      # [NEW] Secret scrubbing, URL/SSRF guard, truncation, escaping
│   │   ├── models.py                        # [MIGRATE] Pydantic v2 domain + manifest + comparison models
│   │   ├── config.py                        # [MIGRATE] Pydantic v2 + TOML precedence + secret-key rejection
│   │   └── protocols.py                     # [EXTEND] Capabilities, Evaluator version/config, full RunStore
│   ├── observability/
│   │   ├── __init__.py                      # [REUSE] Re-exports
│   │   ├── logging.py                       # [EXTEND] schema_version, correlation IDs, value scrubbing, stderr
│   │   ├── tracing.py                       # [EXTEND] Attribute/error scrubbing, run_id, parent span helpers
│   │   └── metrics.py                       # [REUSE] Thread-safe counters & observations (add model tag)
│   ├── storage/
│   │   ├── __init__.py                      # [REUSE] Re-exports
│   │   ├── migrations.py                    # [NEW] PRAGMA user_version forward-only migrations
│   │   ├── memory.py                        # [EXTEND] Extended RunStore, immutability, spans, prune
│   │   └── sqlite.py                        # [FIX/EXTEND] WAL, busy_timeout, non-destructive INSERT, v1 schema
│   ├── providers/
│   │   ├── __init__.py                      # [EXTEND] Export FakeProvider (+ MockProvider alias)
│   │   ├── base.py                          # [EXTEND] ProviderCapabilities
│   │   ├── http.py                          # [MIGRATE] HTTPX client, timeouts, no-redirect, cap, retry/backoff
│   │   ├── mock.py                          # [EXTEND] FakeProvider + scripted errors (MockProvider alias)
│   │   ├── openai_compat.py                 # [MIGRATE] HTTPX + full normalized dialect mapping
│   │   ├── ollama.py                        # [MIGRATE] HTTPX + seed/usage normalization
│   │   └── registry.py                      # [REUSE] Already complete
│   ├── agents/
│   │   ├── __init__.py                      # [REUSE] Re-exports
│   │   ├── base.py                          # [EXTEND] Message-list invoke contract
│   │   ├── prompt_agent.py                  # [EXTEND] seed, timeout, single-turn convenience over messages
│   │   └── runner.py                        # [EXTEND] Resolved model, content_mode, strict_no_tools, SIGINT, spans
│   ├── evaluation/
│   │   ├── __init__.py                      # [EXTEND] Export build_evaluator & evaluators
│   │   ├── evaluators.py                    # [EXTEND] version/config, error-run guard, collapse_ws, regex safety
│   │   ├── suite.py                         # [EXTEND] Manifest spec emission helper
│   │   └── registry.py                      # [NEW] Moved build_evaluator() out of api/service.py
│   ├── benchmark/
│   │   ├── __init__.py                      # [EXTEND] Re-exports public benchmark API
│   │   ├── dataset.py                       # [NEW] JSON + streaming JSONL loader, dedup, canonical SHA-256
│   │   ├── runner.py                        # [FIX/EXTEND] Split out; manifest, repeats, variance, SIGINT, fix model
│   │   ├── compare.py                       # [NEW] Baseline vs candidate delta & regression gates
│   │   └── reports.py                       # [NEW] Split out; text, Markdown, JSON, CSV + escaping
│   ├── api/
│   │   ├── __init__.py                      # [REUSE] Re-exports
│   │   ├── service.py                       # [EXTEND] Primary facade for CLI + SDK (run/eval/bench/compare/replay/runs/doctor)
│   │   └── app.py                           # [FREEZE] Optional FastAPI extra; no new MVP features, no CLI eager import
│   └── cli/
│       ├── __init__.py                      # [REUSE] Re-exports
│       └── main.py                          # [MIGRATE] Typer thin wrapper, exit codes 0–5, --json, SIGINT
└── tests/
    ├── fixtures/                            # [REUSE/EXTEND] JSON + JSONL + dialect fixtures
    ├── unit/                                # [MIGRATE/EXTEND] Unit & persistence/migration tests
    ├── contract/                            # [NEW] Shared 12-case HTTPX MockTransport provider suite
    └── integration/                         # [MIGRATE/EXTEND] Typer CLI, exit codes, security, RSS/startup tests
```

---

## 2. Core Interfaces & Responsibilities

| Component / Interface | Location | Primary Responsibility | Does NOT Do |
| --- | --- | --- | --- |
| `ToolkitConfig` | `core/config.py` | Strict Pydantic v2 config (`load()`: `CLI > env > TOML > defaults`, replace-not-merge `explicit config_path > .agentops.toml > pyproject.toml [tool.agentops]`; `from_env()`: env + defaults only); root-only exact `api_key_env` exemption; translates `load()`/`from_env()` errors safely to `ConfigurationError` without echoing untrusted keys/values | Read API key values into config files or logs, or perform outbound URL/DNS/SSRF validation (deferred to `T012`) |
| `Security Helpers` | `core/security.py` | `redact_mapping`, `scrub_text`, `validate_outbound_url`, `safe_endpoint_label`, `truncate_output`, `escape_markdown_cell`, `escape_csv_cell` | Perform network IO, DNS resolution / rebinding protection, or persist state |
| `ModelProvider` (Protocol) | `core/protocols.py` | Vendor-neutral `generate(ProviderRequest) -> ProviderResponse` + `capabilities` | Manage SQLite, retries outside HTTP layer, or tool execution |
| `ProviderRegistry` | `providers/registry.py` | Register/lookup/list named providers with duplicate guard | Construct env-dependent clients implicitly |
| `HttpJsonClient` | `providers/http.py` | Execute POST JSON via HTTPX with timeouts, `follow_redirects=False`, byte cap, retry/backoff, `MockTransport` hook | Know OpenAI or Ollama response schemas |
| `BaseAgent` / `PromptAgent` | `agents/` | Convert prompt/messages + agent params into `ProviderRequest`, call injected `ModelProvider` | Write logs, touch SQLite, or execute tools |
| `AgentRunner` | `agents/runner.py` | Orchestrate lifecycle, timing, redaction, `tool_calls` guard, `content_mode`, spans, metrics, persistence | Know HTTP details or CLI flags |
| `Evaluator` (Protocol) | `core/protocols.py` | Pure deterministic scoring `(run, case) -> EvaluationResult` with `name`, `version`, `config` | Call LLMs or write to DB |
| `EvaluationSuite` | `evaluation/suite.py` | Compose evaluators, emit `evaluator_specs` for `RunManifest`, aggregate `EvaluationReport` | Mutate runs or manage storage |
| `DatasetLoader` | `benchmark/dataset.py` | Parse JSON / stream JSONL, reject dup IDs & oversize files, compute canonical `dataset_sha256` | Execute agents |
| `BenchmarkRunner` | `benchmark/runner.py` | Run `agents × cases × repeats` sequentially (`concurrency=1`), handle `SIGINT`/`--fail-fast`, save manifest & summary | Render tables or parse CLI args |
| `compare_benchmarks()` | `benchmark/compare.py` | Diff two stored benchmarks, flag manifest mismatch, evaluate regression thresholds | Re-run providers |
| `RunStore` (Protocol) | `core/protocols.py` | Persist/query immutable `runs`/`manifests`, `evaluations`, `benchmarks`, `spans`; `prune` & `export` | Format CLI output or construct models via network |
| `Tracer` / `MetricsCollector` / `StructuredLogger` | `observability/` | In-memory spans, thread-safe counters/timings, `stderr` JSONL logs with redaction | Ship telemetry to external clouds |
| `AgentOpsService` | `api/service.py` | Framework-agnostic use-case orchestration called by Typer CLI (and frozen FastAPI) | Import `typer`, `fastapi`, or `uvicorn` |
| `agentops` CLI | `cli/main.py` | Parse args (Typer), render `text`/`markdown`/`json`/`csv` to `stdout`, logs to `stderr`, map errors to exit codes `0`–`5` | Contain business logic or SQL |

---

## 3. Provider Contracts

### 3.1 Normalized Models (Pydantic v2, `ConfigDict(extra="forbid", frozen=True)`)
- **`ProviderCapabilities`**: `supports_seed: bool`, `supports_system_role: bool`, `supports_usage: bool`, `requires_auth: bool`, `is_local: bool`.
- **`Message`**: `role: Literal["system", "user", "assistant", "tool"]`, `content: str`. (`"tool"` is passive data only; zero execution.)
- **`TokenUsage`**: `prompt_tokens: int >= 0`, `completion_tokens: int >= 0`, computed `total_tokens: int`.
- **`ProviderRequest`**: `messages: tuple[Message, ...]` (min len 1), `model: str | None`, `temperature: float` (`0.0 <= t <= 2.0`), `max_tokens: int | None` (`> 0`), `seed: int | None`, `timeout_seconds: float | None` (`> 0`), `metadata: dict[str, Any]`.
- **`ProviderResponse`**: `content: str`, `model: str`, `provider: str`, `usage: TokenUsage`, `usage_reported: bool`, `latency_ms: float >= 0`, `finish_reason: str | None = None`, `system_fingerprint: str | None = None`, `tool_calls_ignored: bool = False`, `truncated: bool = False`, `raw: dict[str, Any] | None = None`.

### 3.2 Built-In Implementations
- **`OpenAICompatibleProvider`**: `POST {base_url}/chat/completions`; reads `api_key` or `os.environ.get(api_key_env)`; honors `ToolkitConfig.openai_base_url`; sends `Authorization: Bearer <key>` only if key set; forwards `seed` when provided; sets `tool_calls_ignored=True` if `choices[0].message.tool_calls` is non-empty; hides secrets in `__repr__`.
- **`OllamaProvider`**: `POST {base_url}/api/chat` (`stream=False`); default `http://127.0.0.1:11434`; maps `temperature` → `options.temperature`, `max_tokens` → `options.num_predict`, `seed` → `options.seed`; maps `prompt_eval_count`/`eval_count` → `TokenUsage` (`usage_reported` true iff either key present); sets `tool_calls_ignored=True` if `message.tool_calls` is non-empty.
- **`FakeProvider`** (with `MockProvider` alias): in-memory response map, callable responder, scripted error list for retry testing, configurable latency, `call_history: list[ProviderRequest]`.

### 3.3 Retry & Error Mapping Contract
| Condition | Error Class | `error_code` | Retryable |
| --- | --- | --- | --- |
| `401`, `403` | `ProviderAuthError` | `PROVIDER_AUTH` | No |
| `429` | `ProviderRateLimitError` | `PROVIDER_RATE_LIMIT` | Yes (honor `Retry-After <= 30s`) |
| `500` | `ProviderServerError` | `PROVIDER_SERVER` | No (or configurable; default 502/503/504 only per spec §10.2) |
| `502`, `503`, `504` | `ProviderServerError` | `PROVIDER_SERVER` | Yes |
| `400`, `404`, `422` | `ProviderBadRequestError` | `PROVIDER_BAD_REQUEST` | No |
| Connect error / reset / read timeout | `ProviderConnectionError` / `ProviderTimeoutError` | `PROVIDER_CONNECTION` / `PROVIDER_TIMEOUT` | Yes |
| Invalid JSON / missing `content` | `ProviderResponseError` | `PROVIDER_RESPONSE` | No |
| Malformed URL / missing host / unsupported scheme | `ConfigurationError` | `CONFIG_ERROR` | No (exit `2`) |
| `3xx` redirect / oversize / disallowed non-loopback HTTP / blocked link-local or metadata destination | `PolicyError` | `POLICY_ERROR` | No (exit `5`) |

- Backoff: `min(10.0, 0.5 * 2**(attempt-1)) + uniform(0.0, 0.25)`, default `max_retries=2` (injectable `sleep` fn for zero-delay unit tests).

---

## 4. Agent Execution Lifecycle

```mermaid
sequenceDiagram
    participant Caller as CLI / Service
    participant Runner as AgentRunner
    participant Tracer as Tracer
    participant Agent as BaseAgent
    participant Prov as ModelProvider
    participant Sec as core.security
    participant Store as RunStore

    Caller->>Runner: run(agent, prompt_or_messages, content_mode, strict_no_tools)
    Runner->>Runner: Validate non-empty input & serializable metadata
    Runner->>Tracer: span("agent.run", trace_id, parent_span_id)
    Runner->>Tracer: span("provider.generate")
    Runner->>Agent: invoke(messages, model, params)
    Agent->>Prov: generate(ProviderRequest) [HTTPX retry inside]
    Prov-->>Agent: ProviderResponse (or ToolkitError)
    Runner->>Sec: truncate_output + check tool_calls_ignored + scrub_text(error/raw)
    Runner->>Runner: Build immutable AgentRun (status: ok|error|cancelled)
    Runner->>Runner: Emit JSONL event to stderr + update MetricsCollector
    Runner->>Store: save_run(AgentRun) + save_spans(spans) [if enabled]
    Runner-->>Caller: AgentRun
```

- **State transitions**: `created → validating → tracing → invoking (⇄ retrying) → normalizing → safety_check → persisting → {ok | error | cancelled}`.
- **Cancellation**: On `KeyboardInterrupt`, record current run as `status="cancelled"`, flush pending writes, re-raise so `BenchmarkRunner` marks benchmark `status="aborted"` and CLI exits `4`.

---

## 5. Event & Telemetry Schemas

### 5.1 Structured Log Event (`stderr`, newline-delimited JSON)
Required base fields on every record:
- `schema_version`: `"1.0"`
- `timestamp`: ISO-8601 UTC string
- `level`: `"DEBUG" | "INFO" | "WARNING" | "ERROR"`
- `logger`: `"agentops_toolkit"`
- `event`: one of the 12 canonical names from spec §7.2 (`provider_request_started`, `provider_request_retry`, `provider_request_completed`, `provider_request_failed`, `tool_calls_ignored`, `agent_run_completed`, `agent_run_failed`, `benchmark_started`, `benchmark_completed`, `storage_migration_applied`, `storage_pruned`, `security_policy_blocked`)
- Correlation fields (optional `str | None`): `trace_id`, `span_id`, `parent_span_id`, `run_id`, `benchmark_id`
- Event-specific attributes (always passed through `core.security.redact_mapping` + `scrub_text`).

### 5.2 Span & Metrics Models
- **`Span`**: `span_id` (16 hex), `trace_id` (32 hex), `parent_span_id | None`, `run_id | None`, `name`, `start_time_ns`, `duration_ms`, `status: "ok"|"error"`, `error: str | None` (scrubbed), `attributes: dict[str, Any]` (redacted).
- **`MetricsCollector`**: Counters `agent.runs.total`, `agent.runs.tokens`, `provider.retries.total`; observations `agent.runs.latency_ms`. Tags: `{agent, provider, model, status}`.

---

## 6. Evaluation & Reproducibility Schemas (Pydantic v2)

> **Verified `T005` implementation notes**: All models use `ConfigDict(extra="forbid", frozen=True, strict=True)` (shallow immutability only; nested dicts/lists remain mutable in place). Tuple fields accept JSON arrays via `model_validate_json()`, while `model_validate()` enforces Python `tuple` strictly. `canonical_json_sha256()` sets `allow_nan=False`. `AgentRun.run_id` rejects `""`, `DatasetCase.id` is optional (`None` valid) and rejects `""` when supplied, `EvaluationReport.evaluation_id` and `created_at` remain temporarily nullable until `T011`/`T017`, `AgentBenchmarkSummary` enforces the five cross-field invariants (`total_tokens == prompt_tokens + completion_tokens`, `passed_cases <= total_trials`, `error_count <= total_trials`, `passed_cases + error_count <= total_trials`, `p50_latency_ms <= p95_latency_ms`), and `ComparisonReport.metric_deltas` rejects non-finite floats (`NaN`, `+inf`, `-inf`).

- **`DatasetCase`**: `id: str | None = None` (`min_length=1` when supplied; unique default `case-XXXX` generated in `T018`), `prompt: str` (non-empty), `expected: str | None = None`, `metadata: dict[str, Any] = {}`, `evaluators: list[EvaluatorSpec] | None = None`.
- **`EvaluatorSpec`**: `name: str`, `version: str`, `config: dict[str, Any]`.
- **`EvaluationResult`**: `evaluator: str`, `evaluator_version: str | None = None`, `passed: bool`, `score: float` (`0.0 <= score <= 1.0`), `reason: str`, `details: dict[str, Any] = {}`.
- **`EvaluationReport`**: `evaluation_id: str | None = None` *(target non-null in `T011`/`T017`)*, `schema_version: str = "1.0"`, `run_id: str`, `manifest_id: str | None`, `results: tuple[EvaluationResult, ...]`, `passed: bool`, `average_score: float`, `created_at: str | None = None` *(target non-null in `T011`/`T017`)*.
- **`RunManifest`** (immutable): `manifest_id`, `schema_version="1.0"`, `kind: "eval"|"benchmark"|"replay"`, `created_at`, `dataset_name`, `dataset_sha256` (over canonical UTF-8 JSON of parsed cases, `allow_nan=False`), `case_count`, `source_manifest_id | None`, `evaluator_specs: list[EvaluatorSpec]`, `agent_configs: list[AgentConfigSnapshot]`, `repeats`, `concurrency=1`, `content_mode: "full"|"hash"|"omit"`, `retry_policy`, `environment: {toolkit_version, python_version, platform, git_commit_sha | None}`.
- **`AgentBenchmarkSummary`**: `agent_name`, `provider_name`, `requested_model`, `resolved_models: list[str]`, `total_cases`, `total_trials`, `passed_cases`, `error_count`, `pass_rate`, `all_pass_rate`, `mean_score`, `std_dev_score`, `mean_latency_ms`, `p50_latency_ms`, `p95_latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd: float | None`.
- **`ComparisonReport`**: `baseline_id`, `candidate_id`, `dataset_match: bool`, `evaluator_match: bool`, `warnings: list[str]`, `metric_deltas: dict[str, float]` (finite floats only), `cases: {regressed, improved, errored, unchanged}`, `regression_passed: bool`.

---

## 7. SQLite Data Models (`user_version = 1`)

Connection PRAGMAs on every open: `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, `PRAGMA journal_mode = WAL` (file DBs only).

- **`manifests`**: `(manifest_id TEXT PK, schema_version TEXT, kind TEXT, dataset_sha256 TEXT, source_manifest_id TEXT, payload_json TEXT, created_at TEXT)` + index on `dataset_sha256`.
- **`benchmarks`**: `(benchmark_id TEXT PK, manifest_id TEXT FK -> manifests, status TEXT, summary_json TEXT, created_at TEXT)`.
- **`runs`**: `(run_id TEXT PK, agent_name TEXT, provider_name TEXT, model TEXT, requested_model TEXT, content_mode TEXT, prompt TEXT, prompt_sha256 TEXT, output TEXT, output_sha256 TEXT, latency_ms REAL, prompt_tokens INT, completion_tokens INT, usage_reported INT, status TEXT, error_code TEXT, error TEXT, truncated INT, tool_calls_ignored INT, trace_id TEXT, created_at TEXT, metadata_json TEXT, raw_json TEXT)` + indexes on `(created_at DESC, rowid DESC)`, `agent_name`, `provider_name`, `trace_id`.
- **`benchmark_items`**: `(id INTEGER PK AUTOINCREMENT, benchmark_id TEXT FK -> benchmarks ON DELETE CASCADE, case_id TEXT, trial_index INT, run_id TEXT FK -> runs ON DELETE CASCADE)` + index on `benchmark_id`.
- **`evaluations`**: `(evaluation_id TEXT PK, run_id TEXT FK -> runs ON DELETE CASCADE, manifest_id TEXT FK -> manifests, passed INT, average_score REAL, results_json TEXT, created_at TEXT)` + index on `run_id`.
- **`spans`**: `(span_id TEXT PK, trace_id TEXT, parent_span_id TEXT, run_id TEXT FK -> runs ON DELETE CASCADE, name TEXT, duration_ms REAL, status TEXT, error TEXT, attributes_json TEXT, start_time_ns INT)` + index on `trace_id`.

**Write & Migration Rules**:
- Plain `INSERT` (never `INSERT OR REPLACE`) on `runs` and `manifests`; `sqlite3.IntegrityError` maps to `StorageError("Immutable record already exists")`.
- Forward-only numbered migrations in `storage/migrations.py` execute inside a transaction and bump `PRAGMA user_version`.
- Upgrading an existing `e968f8c` DB (`user_version = 0` with old `runs`/`evaluations` tables) runs additive non-destructive `ALTER TABLE` / `CREATE TABLE IF NOT EXISTS` migration; unknown future `user_version > 1` fails fast with `StorageError`.

---

## 8. Dependency Boundaries

```mermaid
flowchart TD
    CLI["cli (Typer)"] --> SVC["api.service (AgentOpsService)"]
    API["api.app (FastAPI, FROZEN optional)"] --> SVC
    SVC --> BENCH["benchmark"]
    SVC --> EVAL["evaluation"]
    SVC --> AGENTS["agents"]
    SVC --> PROV["providers"]
    SVC --> STORE["storage"]
    SVC --> OBS["observability"]
    BENCH --> AGENTS
    BENCH --> EVAL
    BENCH --> STORE
    BENCH --> CORE["core (errors, security, models, config, protocols)"]
    AGENTS --> OBS
    AGENTS --> STORE
    AGENTS --> CORE
    EVAL --> CORE
    PROV --> CORE
    STORE --> CORE
    OBS --> CORE
```

- **Allowed third-party imports per layer**:
  - `core`: `pydantic` (+ stdlib `tomllib`, `re`, `hashlib`, `urllib.parse`, `ipaddress`). **No `httpx`, `typer`, `fastapi`.**
  - `providers`: `httpx` (+ `core`). **No `typer`, `fastapi`, `sqlite3`, vendor SDKs.**
  - `storage`: stdlib `sqlite3` (+ `core`). **No `httpx`, `typer`, `fastapi`, ORMs.**
  - `agents`, `evaluation`, `benchmark`, `observability`: `core` + allowed internal siblings only.
  - `api.service`: internal toolkit modules only. **No `typer`, `fastapi`, `uvicorn`.**
  - `cli`: `typer` + `api.service` + `core`. **No `fastapi`, `uvicorn`, `api.app`.**
  - `api.app` (frozen): lazy-imports `fastapi`/`pydantic` inside `create_app()`.

---

## 9. Security Boundaries

| Boundary | Trusted / Untrusted | Enforcement Module | Controls |
| --- | --- | --- | --- |
| Local config & env | Semi-trusted local files / env | `core/config.py`, `core/security.py` | Parse TOML with `tomllib`; forbid literal secret keys in config files; `doctor` prints `set: bool` only |
| Outbound HTTP | Untrusted remote URLs & responses | `providers/http.py`, `core/security.py` | Scheme `http`/`https` + non-empty host (`ConfigurationError` otherwise); loopback-only plain `http://` unless `--allow-insecure-http` (mapped directly to `validate_outbound_url(..., allow_insecure_http=...)`, `PolicyError` otherwise); always block `169.254.0.0/16` (incl. IPv4-mapped IPv6) and `metadata.google.internal` (case-insensitive, trailing dot) with no override in `T004`; `T004` does not globally block RFC1918 (preserves Ollama/LAN compatibility; provider-specific/user-configurable private-destination policy is a `T012` design concern); non-mapped IPv6 link-local addresses, IPv6 cloud metadata destinations, and alternative numeric IP encodings are outside `T004` and must be explicitly evaluated in `T012`; in `T012`, the connection MUST be bound to the validated destination so DNS resolution changes or rebinding cannot bypass the SSRF policy (if HTTPX cannot guarantee this, use an explicitly documented fail-closed approach; not claimed in `core/security.py`); `follow_redirects=False`; explicit timeouts; `10 MiB` body cap; sanitize URL userinfo/query in errors |
| Model outputs & `tool_calls` | Untrusted model output | `agents/runner.py`, `providers/*` | Never execute `tool_calls`; flag `tool_calls_ignored` or raise `PolicyError` (`--strict-no-tools`); truncate `> 1 MiB` output |
| Telemetry & errors | Internal sinks (may leak secrets) | `observability/logging.py`, `tracing.py`, `core/security.py` | Key-based + value-based scrubbing (`Bearer`, `sk-...`, registered secret values); `stderr`-only logs |
| Datasets & regexes | Untrusted third-party inputs | `benchmark/dataset.py`, `evaluation/evaluators.py` | Size caps (`50 MiB` JSON, `1 MiB` JSONL line), duplicate-ID rejection, regex syntax/input-length guards |
| Local SQLite & exports | Untrusted strings saved/rendered | `storage/sqlite.py`, `benchmark/reports.py` | 100% parameterized SQL; immutable `runs`; optional `--content-mode hash|omit`; `--store-raw` off by default; Markdown pipe/newline escaping & CSV formula neutralization |

---

## 10. Testing Strategy

1. **Unit (`tests/unit/`)**: Pydantic strict validation, TOML config precedence, error codes, `core/security.py` scrubbing/SSRF/escaping, `FakeProvider`, all 5 evaluators (+ error-run guard & regex safety), dataset JSON/JSONL + SHA-256, benchmark stats & `compare`, tracing/metrics/stderr logging, `InMemoryStore` immutability.
2. **Contract (`tests/contract/`)**: Shared 12-case `httpx.MockTransport` suite parametrized across `OpenAICompatibleProvider` and `OllamaProvider` (valid/no-usage, headers, model override, `401/403`, `429` + `Retry-After`, `502/503/504`, timeout/conn, malformed JSON, `>10 MiB` body, `302` redirect block, `tool_calls` ignored). Retry tests inject a fake sleep callable (0 ms test runtime).
3. **Persistence (`tests/unit/test_storage.py`, `test_migrations.py`)**: SQL injection strings, `run_id` immutability (zero cascade deletion), `v0→v1` migration & future-version refusal, `busy_timeout` lock check, `content_mode` (`full`/`hash`/`omit`), `prune --dry-run` vs. real prune.
4. **Integration (`tests/integration/`)**: Typer `CliRunner` covering every command, exit codes `0`–`5`, valid JSON `stdout` with logs isolated to `stderr`, graceful `SIGINT` abort, CLI `--help` cold start `< 500 ms`, no eager `fastapi`/`uvicorn` import, 100-case JSONL benchmark RSS `< 100 MiB`, redaction sweep across all sinks.
5. **Opt-in Live (`@pytest.mark.live`)**: Excluded from default CI (`addopts = -m 'not live'`). Manual smoke tests against real Ollama or OpenAI-compatible gateway.
6. **CI Verification Gate**: `uv sync --frozen` → `ruff check .` → `ruff format --check .` → `mypy` → `pytest` on Python `3.11–3.14`.

## Complexity Tracking

No Constitution violations requiring exceptions. Runtime dependencies are strictly `{pydantic, httpx, typer}` + stdlib `sqlite3`.
