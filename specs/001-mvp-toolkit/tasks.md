# Implementation Tasks: AgentOps Toolkit MVP (`001-mvp-toolkit`)

- **Input**: [`plan.md`](plan.md), [`spec.md`](spec.md), [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)
- **Status**: Phase 0 Complete; Phase 1 In Progress — `T001` and `T002` complete, committed, pushed, and CI-verified on Python `3.11–3.14`; `T003`, `T004`, and `T005` complete and committed (`db4bbdb`, governance `18a389a`); `T006` complete (uncommitted, locally validated: `334 passed`; passed independent implementation and security audits; no remote CI run claimed); `T007`–`T024` not started
- **Ordering**: Strict dependency order (Phase 0 → Phase 4). `[P]` marks tasks that can run in parallel once their dependencies finish.

## Reused Existing Artifacts (No Task Created — Zero Duplication)

The following files from commit `e968f8c` are reused as-is and intentionally have **no** implementation task:
- `LICENSE`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `.gitignore`, `.pre-commit-config.yaml`
- `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/workflows/release.yml`
- `scripts/check.ps1`, `scripts/check.sh`
- `src/agentops_toolkit/__init__.py`, `src/agentops_toolkit/py.typed`
- `src/agentops_toolkit/providers/registry.py` (`ProviderRegistry` already implemented and tested)
- `src/agentops_toolkit/api/app.py` (frozen optional FastAPI extra per `ADR-005`)
- `tests/fixtures/benchmark_cases.json`, `tests/fixtures/eval_dataset.json` (extended only if needed by new tests)

---

## Phase 0: Toolchain & Governance Closeout

*Gate: `OQ-01`–`OQ-04` resolved (`2026-12-25`): incremental layer-by-layer migration (`ADR-002` Option B), frozen `api/app.py` (`ADR-005` Option A), manual Spec Kit structure (`ADR-009` Option B), and `uv.lock`/CI (`ADR-003`, implemented in `T001` [`b6d72a2`], `setup-uv` pinned in `5576cd6`, pushed, and remote CI passed on Python `3.11–3.14`). `T002` (`3c29f14`) is also complete, pushed, and CI-verified on Python `3.11–3.14`. Each layer task MUST be validated independently before starting the next.*

### `T001` — Add Core Runtime Dependencies, `uv.lock`, and CI Lockfile Sync *(Completed 2026-12-25 — `b6d72a2`; CI pin `5576cd6`, pushed & CI passed)*
- **Objective**: Align packaging and CI with Constitution v1.0.0 (`uv`, `pydantic`, `httpx`, `typer`) and add real repository URLs.
- **Files / Modules Affected**: `pyproject.toml`, `uv.lock` (new), `.github/workflows/ci.yml`, `tests/unit/test_packaging.py` (new)
- **Dependencies**: None *(reconciled in `ADR-002`/`ADR-003`)*
- **Acceptance Criteria**:
  - `dependencies` includes `pydantic>=2.9`, `httpx>=0.27`, `typer>=0.12`; `httpx` moved from `[dev]` to runtime deps.
  - `[project.urls]` points to `https://github.com/mirana1365/agentops-toolkit`.
  - `uv.lock` generated and committed; CI uses `uv sync --frozen` across Python `3.11–3.14`.
  - `pytest` default config excludes `live` marker (`-m "not live"`).
- **Required Tests**: Run existing test suite under `uv run pytest` (baseline regression check) and verify lockfile integrity (`uv lock --check`).
- **Definition of Done**: `uv sync --frozen`, `uv lock --check`, `ruff check .`, `mypy`, and existing `pytest` pass cleanly *(committed in `b6d72a2`, `astral-sh/setup-uv` pinned to `v10.4.2` SHA in `5576cd6`, pushed, and remote CI passed on Python `3.11–3.14`; local checks verified `2026-12-25`: 25 passed)*.

### `T002` — Sync Repository Guidance & Architecture Docs `[P]` *(Completed 2026-12-25 — `3c29f14`, pushed & CI passed)*
- **Objective**: Remove stdlib-only / `BenchmarkResult` drift in repo documentation once `T001` is accepted.
- **Files / Modules Affected**: `AGENTS.md`, `README.md`, `docs/architecture.md`
- **Dependencies**: `T001`
- **Acceptance Criteria**:
  - `AGENTS.md` reflects Pydantic v2, HTTPX, Typer, `uv`, security invariants, and frozen `api/app.py`.
  - `README.md` removes "dependency-free / zero-dependency" claims and documents `uv` setup.
  - `docs/architecture.md` matches the actual module layout in `plan.md` §1 and removes nonexistent `BenchmarkResult` reference.
- **Required Tests**: Doc link check (`git diff` review + confirm all referenced paths exist).
- **Definition of Done**: Zero contradiction between Constitution v1.0.0, `AGENTS.md`, `README.md`, and `docs/architecture.md`. *(Committed in `3c29f14`, pushed, and remote CI passed on Python `3.11–3.14`.)*

---

## Phase 1: Core Errors, Security, Models, Config, Observability & SQLite

### `T003` — Expand Typed Error Hierarchy *(Completed 2026-12-25 — uncommitted, locally validated)*
- **Objective**: Add structured `error_code`, `retryable` flag, `PolicyError`, and granular `Provider*Error` subclasses.
- **Files / Modules Affected**: `src/agentops_toolkit/core/errors.py`, `src/agentops_toolkit/core/__init__.py`
- **Dependencies**: `T001`
- **Acceptance Criteria**:
  - Every `ToolkitError` exposes `code: str` and `retryable: bool`.
  - Subclasses cover `ConfigurationError`, `ValidationError`, `PolicyError`, `NotFoundError`, `StorageError`, `AgentExecutionError`, `ProviderError`, `ProviderAuthError`, `ProviderRateLimitError`, `ProviderServerError`, `ProviderTimeoutError`, `ProviderConnectionError`, `ProviderBadRequestError`, `ProviderResponseError`.
- **Required Tests**: `tests/unit/test_core.py` — verify inheritance, `code`, and `retryable` defaults for every subclass.
- **Definition of Done**: `mypy --strict`, `ruff`, and unit tests pass; no circular imports. *(Implemented in `core/errors.py`, `core/__init__.py`, and `tests/unit/test_core.py` — uncommitted. Local validation: `tests/unit/test_core.py` 47 passed, full suite 167 passed, `ruff check`/`format`, `mypy`, and `git diff --check` passed.)*

### `T004` — Create Centralized Security Utilities (`core/security.py`) `[P]` *(Completed 2026-12-25 — uncommitted, locally validated)*
- **Objective**: Provide one canonical module for secret scrubbing, URL/SSRF validation, output truncation, and report escaping.
- **Files / Modules Affected**: `src/agentops_toolkit/core/security.py` (new), `src/agentops_toolkit/core/__init__.py`
- **Dependencies**: `T003`
- **Acceptance Criteria**:
  - `redact_mapping(fields: Mapping[str, Any], *, secrets: Collection[str] | None = None) -> dict[str, Any]` redacts sensitive keys (exempting exact `prompt_tokens`, `completion_tokens`, `total_tokens`) and recursively scrubs mappings, lists, and tuples while preserving list/tuple structure.
  - `scrub_text(text: str, *, secrets: Collection[str] | None = None) -> str` replaces supplied secret values, `Bearer ...`, and `sk-...` patterns with `[REDACTED]`.
  - `validate_outbound_url(url: str, *, allow_insecure_http: bool = False) -> str` returns the validated original URL string (CLI `--allow-insecure-http` maps directly to `allow_insecure_http`, no second independent setting); raises `ConfigurationError` for malformed URLs, missing hosts, and unsupported schemes; raises `PolicyError` for disallowed non-loopback plain `http://` (unless `allow_insecure_http=True`) and for blocked destinations (complete IPv4 `169.254.0.0/16` after IPv4-mapped IPv6 normalization, and `metadata.google.internal` case-insensitive including trailing-dot variants), with no metadata override even when `allow_insecure_http=True`. Must not globally block RFC1918 private addresses (preserves Ollama/LAN compatibility; provider-specific/user-configurable private-destination policy is deferred to `T012`). Does not claim DNS-rebinding protection (`T012` MUST bind connections to the validated destination or use an explicitly documented fail-closed approach). `safe_endpoint_label()` strips `user:pass@` and `?query=`.
  - `truncate_output(text: str, max_chars: int = 1_048_576) -> tuple[str, bool]` truncates strings beyond `max_chars` returning `(text, truncated)`.
  - `escape_markdown_cell()` escapes `|` and newlines; `escape_csv_cell()` neutralizes `=`, `+`, `-`, `@`, `\t`, `\r` prefixes.
- **Required Tests**: `tests/unit/test_security.py` — cover every function including IPv4/IPv6 loopback, metadata IPs, nested dicts, secrets in strings, RTL Unicode, and CSV formula payloads.
- **Definition of Done**: 100% pass on security unit tests, `mypy --strict`, and `ruff`. *(Implemented in `core/security.py`, additive exports in `core/__init__.py`, and `tests/unit/test_security.py` — uncommitted. Local validation: `tests/unit/test_security.py` 98 passed, full suite 167 passed, `ruff check`/`format`, `mypy` [34 source files], and `git diff --check` passed. Caller integration remains pending in `T008`, `T012`, `T016`, and `T019`. No DNS resolution/rebinding protection exists in `T004`; non-mapped IPv6 link-local addresses, IPv6 cloud metadata destinations, alternative numeric IP encodings, and RFC1918 destination policy remain `T012` obligations.)*

### `T005` — Migrate Core Domain & Reproducibility Models to Pydantic v2 `[P]` *(Completed 2026-12-25 — uncommitted, locally validated)*
- **Objective**: Replace dataclasses in `core/models.py` with strict frozen Pydantic v2 models including manifest, dataset, benchmark, and comparison schemas.
- **Files / Modules Affected**: `src/agentops_toolkit/core/models.py`, `src/agentops_toolkit/core/__init__.py`
- **Dependencies**: `T003`
- **Acceptance Criteria**:
  - Models include `Message`, `TokenUsage`, `ProviderCapabilities`, `ProviderRequest`, `ProviderResponse`, `AgentRun`, `DatasetCase`, `EvaluatorSpec`, `EvaluationResult`, `EvaluationReport`, `RunManifest`, `AgentConfigSnapshot`, `AgentBenchmarkSummary`, `ComparisonReport`.
  - `schema_version="1.0"` present on `AgentRun`, `EvaluationReport`, `RunManifest`.
  - `content_mode` (`"full"|"hash"|"omit"`) and SHA-256 helpers implemented; `usage_reported`, `requested_model`, `truncated`, `tool_calls_ignored`, `error_code` fields present.
  - Strict validation rejects empty prompts, negative tokens, `temperature` outside `[0.0, 2.0]`, and `max_tokens <= 0`.
- **Required Tests**: `tests/unit/test_core.py` — round-trip JSON serialization, boundary validation errors, `model_dump()`/`model_validate()`.
- **Definition of Done**: `mypy --strict`, `ruff`, and unit tests pass; no `dataclasses` remaining in `core/models.py`. *(Implemented in `core/models.py`, additive exports in `core/__init__.py`, `tests/unit/test_core.py`, and two positional-to-keyword test edits in `tests/unit/test_storage.py` — uncommitted. Passed implementation, independent adversarial audit, and audit-fix pass. Local validation: `tests/unit/test_core.py` `109 passed`, full suite `229 passed`, `ruff check`/`format`, `mypy src` [34 source files], and `git diff --check` passed; no remote CI run claimed. Verified contracts: `extra="forbid"`, `frozen=True` [shallow immutability only], `strict=True`, JSON array deserialization via `model_validate_json()`, `ComparisonReport.metric_deltas` rejects non-finite floats, `canonical_json_sha256()` sets `allow_nan=False`, `AgentBenchmarkSummary` enforces five cross-field invariants, `AgentRun.run_id` rejects `""`, `DatasetCase.id` is optional and rejects `""` when supplied, and `EvaluationReport.evaluation_id`/`created_at` remain temporarily nullable until `T011`/`T017`. Deferred items tracked in `T011`, `T013`–`T016`, `T017`, and `T019`.)*

### `T006` — Migrate Configuration to Pydantic v2 With TOML Precedence *(Completed 2026-12-25 — uncommitted, locally validated)*
- **Objective**: Implement deterministic `CLI > env > TOML > defaults` config loading with strict secret-key rejection in config files.
- **Files / Modules Affected**: `src/agentops_toolkit/core/config.py`, `src/agentops_toolkit/core/__init__.py`
- **Dependencies**: `T003`, `T004`, `T005`
- **Acceptance Criteria**:
  - Reads optional `.agentops.toml` or `[tool.agentops]` in `pyproject.toml` via stdlib `tomllib`.
  - Rejects literal `api_key`, `token`, `password`, or `secret` keys in TOML files with `ConfigurationError` (allows `api_key_env`).
  - Supports `max_retries` (`0..5`), `allow_insecure_http`, `strict_no_tools`, `busy_timeout_ms`, `max_response_bytes`, `max_output_chars`.
- **Required Tests**: `tests/unit/test_config.py` — precedence matrix tests, invalid types, secret-key rejection, missing file fallback.
- **Definition of Done**: `mypy --strict`, `ruff`, and unit tests pass. *(Implemented in `core/config.py`, additive `LogLevel` export in `core/__init__.py`, one-line direct-construction assertion update in `tests/unit/test_core.py`, and `tests/unit/test_config.py` — uncommitted. Passed independent implementation and security audits. Local validation: `tests/unit/test_config.py` `105 passed`, full suite `334 passed`, `ruff check`/`format`, `mypy --strict src` [34 source files], and `git diff --check` passed; no remote CI run claimed. Verified contract: `ConfigDict(extra="forbid", frozen=True, strict=True)`; `CLI > env > TOML > defaults` with replace-not-merge `explicit config_path > .agentops.toml > pyproject.toml [tool.agentops]`; `from_env()` loads env + defaults only (no ambient TOML); `A-08` resolved (`max_retries=2` default, `0..5`); recursive prohibited-key rejection with exact root-only `api_key_env` exemption and generic error message; direct `ToolkitConfig(...)` / `model_validate(...)` raises native `pydantic.ValidationError` while `load()`/`from_env()` translate validation, `TOMLDecodeError`, `UnicodeDecodeError`, and `OSError` safely to `ConfigurationError` without echoing untrusted `err["loc"]` keys or raw values. Performs no outbound URL, DNS, or SSRF validation; `ADR-008` remains `Proposed`, `OQ-08` remains `Partially Resolved`, and `T012` owns DNS-binding/SSRF and HTTP retry execution.)*

### `T007` — Extend Structural Protocols (`core/protocols.py`)
- **Objective**: Update `ModelProvider`, `Evaluator`, and `RunStore` protocols to match MVP contracts.
- **Files / Modules Affected**: `src/agentops_toolkit/core/protocols.py`
- **Dependencies**: `T005`
- **Acceptance Criteria**:
  - `ModelProvider` adds `capabilities: ProviderCapabilities`.
  - `Evaluator` adds `version: str`, `config: dict[str, Any]`, and accepts `AgentRun` + `expected`/`metadata`.
  - `RunStore` adds `save_manifest`, `get_manifest`, `save_benchmark`, `get_benchmark`, `list_benchmarks`, `save_spans`, `list_spans`, `prune_runs`, `export_runs`.
- **Required Tests**: Runtime `isinstance()` protocol checks in `tests/unit/test_core.py` (final consumer coverage verified in `T010`, `T011`, `T013`, `T017`).
- **Definition of Done**: `mypy --strict` and `ruff` pass.

### `T008` — Upgrade Logging & Tracing With Schema v1.0 & Value Scrubbing `[P]`
- **Objective**: Align `StructuredLogger` and `Tracer` with §5 event schemas and reuse `core/security.py`.
- **Files / Modules Affected**: `src/agentops_toolkit/observability/logging.py`, `src/agentops_toolkit/observability/tracing.py`, `src/agentops_toolkit/observability/metrics.py` (optional `model` tag helper)
- **Dependencies**: `T004`
- **Acceptance Criteria**:
  - Every log line includes `schema_version="1.0"`, `timestamp`, `level`, `logger`, `event`, and optional `trace_id`/`span_id`/`parent_span_id`/`run_id`/`benchmark_id`.
  - Uses `core.security.redact_mapping` + `scrub_text` (supports passing extra registered secret values).
  - Always writes to `stderr` by default (never `stdout`).
  - `Span` supports `run_id` and scrubs `attributes` and `error` on write.
- **Required Tests**: `tests/unit/test_agents_observability.py` — schema fields, correlation propagation, value-level secret scrubbing, `stderr` isolation.
- **Definition of Done**: `mypy --strict`, `ruff`, and observability unit tests pass.

### `T009` — Create SQLite Forward-Only Migrations (`storage/migrations.py`) `[P]`
- **Objective**: Introduce transactional `PRAGMA user_version` schema management covering fresh DBs and safe `v0→v1` upgrades.
- **Files / Modules Affected**: `src/agentops_toolkit/storage/migrations.py` (new)
- **Dependencies**: `T003`
- **Acceptance Criteria**:
  - Fresh DB migrates cleanly to `user_version = 1` creating `manifests`, `benchmarks`, `runs`, `benchmark_items`, `evaluations`, `spans` and all indexes from `plan.md` §7.
  - Existing `e968f8c` DB (`user_version = 0` with legacy `runs`/`evaluations`) upgrades non-destructively preserving existing rows.
  - DB with `user_version > CURRENT_SCHEMA_VERSION` raises `StorageError` without altering data.
- **Required Tests**: `tests/unit/test_migrations.py` — fresh migrate, idempotent re-open, legacy `v0→v1` upgrade preserving rows, future-version refusal.
- **Definition of Done**: `mypy --strict`, `ruff`, and migration tests pass.

### `T010` — Upgrade `InMemoryStore` to Extended `RunStore`
- **Objective**: Keep fast in-memory test backend aligned with `core/protocols.py` and immutable run semantics.
- **Files / Modules Affected**: `src/agentops_toolkit/storage/memory.py`
- **Dependencies**: `T007`
- **Acceptance Criteria**:
  - Implements manifests, benchmarks, spans, `prune_runs(older_than, keep_latest, dry_run)`, `export_runs`.
  - Rejects overwriting an existing `run_id` or `manifest_id` with `StorageError`.
- **Required Tests**: `tests/unit/test_storage.py` — CRUD, immutability, spans, benchmarks, `prune` dry-run vs. real.
- **Definition of Done**: `mypy --strict`, `ruff`, and storage tests pass.

### `T011` — Upgrade `SQLiteStore` (Fix Cascade Bug, WAL, `busy_timeout`, Full Schema)
- **Objective**: Implement full v1 `RunStore` over SQLite with non-destructive inserts and safe retention/export.
- **Files / Modules Affected**: `src/agentops_toolkit/storage/sqlite.py`
- **Dependencies**: `T007`, `T009`
- **Acceptance Criteria**:
  - Sets `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = <ms>`, and `PRAGMA journal_mode = WAL` (file DBs).
  - Plain `INSERT` on `runs` and `manifests` (removes `INSERT OR REPLACE`); duplicate `run_id` raises `StorageError` and leaves existing `evaluations` untouched.
  - Preserves all v1 `AgentRun` fields (incl. `status="cancelled"` round-tripping without coercion to `"ok"`, and `content_mode="hash"|"omit"` round-tripping cleanly) and resolves `EvaluationReport` identity (`evaluation_id`) and timestamp (`created_at`) persistence.
  - 100% parameterized SQL; supports `manifests`, `benchmarks`, `benchmark_items`, `evaluations`, `spans`, `prune_runs` (with orphan cleanup + optional `vacuum`), and `export_runs`.
  - Handles `created_at` ties deterministically via `(created_at DESC, rowid DESC)`.
- **Required Tests**: `tests/unit/test_storage.py` — SQL injection payloads, duplicate-`run_id` non-cascade check, `busy_timeout` lock contention, all v1 `AgentRun` fields incl. `status="cancelled"` and `content_mode` (`full`/`hash`/`omit`) round-trips, `EvaluationReport` identity/timestamp persistence, storage migration compatibility, `prune --dry-run` vs. real + orphan cleanup.
- **Definition of Done**: `mypy --strict`, `ruff`, and SQLite unit tests pass (`SC-009`, `SC-013` backend criteria met).

---

## Phase 2: HTTPX Transport, Providers & Agent Lifecycle

### `T012` — Migrate `providers/http.py` to HTTPX With Retry & Security Guards
- **Objective**: Replace `urllib.request` with an HTTPX JSON client enforcing timeouts, no-redirect, size limits, and transient retries.
- **Files / Modules Affected**: `src/agentops_toolkit/providers/http.py`
- **Dependencies**: `T003`, `T004`, `T006`
- **Acceptance Criteria**:
  - Uses `httpx.Client(follow_redirects=False, timeout=...)` accepting optional injected `httpx.BaseTransport` and `sleep` callable.
  - Calls `core.security.validate_outbound_url()`; rejects `3xx` redirects with `PolicyError`. The connection must be bound to the validated destination so that DNS resolution changes or rebinding cannot bypass the SSRF policy. If the selected HTTPX architecture cannot guarantee this, use an explicitly documented fail-closed approach. Explicitly evaluate non-mapped IPv6 link-local addresses, IPv6 cloud metadata destinations, and alternative numeric IP encodings (outside the verified `T004` baseline), and define provider-specific/user-configurable RFC1918 destination policy.
  - Streams response check to reject payloads `> max_response_bytes` with `PolicyError`.
  - Retries `429`, `502`, `503`, `504`, `ConnectError`, `ReadTimeout`, `RemoteProtocolError` up to `max_retries` with exponential backoff + jitter + `Retry-After` cap (`<= 30s`).
  - Maps HTTP/network/JSON errors to typed `Provider*Error` using `safe_endpoint_label()` (zero header/key/body leaks).
- **Required Tests**: `tests/unit/test_http_client.py` — timeouts, redirect block, oversize body, retry/backoff counts, `Retry-After` honored & capped, URL/metadata IP rejection, secret-free error strings.
- **Definition of Done**: `mypy --strict`, `ruff`, and HTTP client tests pass with 0 real sleeps or network calls.

### `T013` — Extend `BaseProvider` & Export `FakeProvider` `[P]`
- **Objective**: Add `ProviderCapabilities` to `BaseProvider` and upgrade `mock.py` into a full deterministic `FakeProvider` (preserving `MockProvider` alias).
- **Files / Modules Affected**: `src/agentops_toolkit/providers/base.py`, `src/agentops_toolkit/providers/mock.py`, `src/agentops_toolkit/providers/__init__.py`
- **Dependencies**: `T005`, `T007`
- **Acceptance Criteria**:
  - `FakeProvider` supports response map, responder callable, scripted exception sequence, simulated latency, `capabilities`, and `call_history`; accurately sets `usage_reported` to reflect whether usage was actually supplied.
  - `MockProvider` exported as alias/subclass for backward compatibility.
- **Required Tests**: `tests/unit/test_providers.py` — `FakeProvider` determinism, scripted errors, model override resolution.
- **Definition of Done**: `mypy --strict`, `ruff`, and provider tests pass.

### `T014` — Migrate `OpenAICompatibleProvider` to HTTPX & Full Normalization
- **Objective**: Refactor `OpenAICompatibleProvider` onto `HttpJsonClient` and normalize dialect differences safely.
- **Files / Modules Affected**: `src/agentops_toolkit/providers/openai_compat.py`
- **Dependencies**: `T012`, `T013`
- **Acceptance Criteria**:
  - Honors `ToolkitConfig.openai_base_url`, `api_key_env`, `allow_insecure_http`, and `max_retries`.
  - Sets `usage_reported=True` only when `usage` is actually supplied by the provider and `usage_reported=False` when absent; maps `seed`, `finish_reason`, `system_fingerprint`.
  - Detects non-empty `tool_calls` → sets `tool_calls_ignored=True` (never executes).
  - Secret-free `__repr__` and error messages (including `extra_headers`).
- **Required Tests**: `tests/contract/test_provider_contracts.py` (new) — shared 12-case `httpx.MockTransport` matrix run against `OpenAICompatibleProvider`.
- **Definition of Done**: All 12 contract cases, `mypy --strict`, and `ruff` pass.

### `T015` — Migrate `OllamaProvider` to HTTPX & Full Normalization `[P]`
- **Objective**: Refactor `OllamaProvider` onto `HttpJsonClient` and normalize local Ollama responses.
- **Files / Modules Affected**: `src/agentops_toolkit/providers/ollama.py`
- **Dependencies**: `T012`, `T013`
- **Acceptance Criteria**:
  - Defaults to `http://127.0.0.1:11434` (`is_local=True`, `requires_auth=False`, loopback HTTP allowed).
  - Maps `temperature`, `max_tokens` (`num_predict`), `seed`, `prompt_eval_count`/`eval_count` (setting `usage_reported=True` only when usage fields are actually supplied, otherwise `False`).
  - Detects non-empty `message.tool_calls` → sets `tool_calls_ignored=True` (never executes).
- **Required Tests**: `tests/contract/test_provider_contracts.py` — same shared 12-case `httpx.MockTransport` matrix parametrized for `OllamaProvider`.
- **Definition of Done**: All 12 contract cases (`SC-003`), `mypy --strict`, and `ruff` pass.

### `T016` — Upgrade Agent Interface & `AgentRunner` Lifecycle
- **Objective**: Implement full lifecycle from `plan.md` §4 with resolved model tracking, `content_mode`, `strict_no_tools`, child spans, and `SIGINT` flush.
- **Files / Modules Affected**: `src/agentops_toolkit/agents/base.py`, `src/agentops_toolkit/agents/prompt_agent.py`, `src/agentops_toolkit/agents/runner.py`
- **Dependencies**: `T007`, `T008`, `T013`
- **Acceptance Criteria**:
  - `BaseAgent.invoke` accepts `str | Sequence[Message]`; `PromptAgent` adds `seed` and `timeout_seconds`.
  - Records resolved `model` (and `requested_model`), preserves `usage_reported` semantics from `ProviderResponse`, and records `truncated`, `tool_calls_ignored`, `error_code`, scrubbed `error`.
  - `--strict-no-tools` (`strict_no_tools=True`) raises/records `PolicyError` when `tool_calls_ignored=True`.
  - Supports `content_mode` (`full`/`hash`/`omit`), persists spans when `store` attached, emits `agent_run_completed`/`agent_run_failed`/`tool_calls_ignored` events.
  - Handles `KeyboardInterrupt` by persisting `status="cancelled"` and re-raising.
- **Required Tests**: `tests/unit/test_agents_observability.py` — lifecycle spans, `strict_no_tools`, `content_mode`, truncation, error scrubbing, `KeyboardInterrupt` flush.
- **Definition of Done**: `mypy --strict`, `ruff`, and agent tests pass.

---

## Phase 3: Evaluation, Datasets, Benchmarking, Compare, Replay & Service

### `T017` — Upgrade Evaluators, Suite & Extract `evaluation/registry.py` `[P]`
- **Objective**: Add evaluator versioning/specs, error-run safety guard, regex bounds, and decouple `build_evaluator()` from `api/service.py`.
- **Files / Modules Affected**: `src/agentops_toolkit/evaluation/evaluators.py`, `src/agentops_toolkit/evaluation/suite.py`, `src/agentops_toolkit/evaluation/registry.py` (new), `src/agentops_toolkit/evaluation/__init__.py`
- **Dependencies**: `T005`, `T007`
- **Acceptance Criteria**:
  - All 5 evaluators expose `version="1.0"` and `config: dict[str, Any]`.
  - Non-`"ok"` runs automatically evaluate as `passed=False`, `score=0.0`, `reason="run_status=<status>"`.
  - `ExactMatchEvaluator` supports `collapse_whitespace`; `RegexEvaluator` validates syntax at init and caps input length.
  - `EvaluationSuite.specs()` emits `list[EvaluatorSpec]` for `RunManifest`; resolves `EvaluationReport` identity (`evaluation_id`) and timestamp (`created_at`) generation and required-field semantics alongside `T011`.
  - `build_evaluator()` lives in `evaluation/registry.py` (re-exported by `evaluation`).
- **Required Tests**: `tests/unit/test_evaluation.py` — error-run guard, `collapse_whitespace`, invalid regex, `EvaluationSuite.specs()`, `build_evaluator()`.
- **Definition of Done**: `mypy --strict`, `ruff`, and evaluation unit tests pass.

### `T018` — Create Dataset Loader (`benchmark/dataset.py`) `[P]`
- **Objective**: Support validated JSON array and streaming JSONL datasets with canonical SHA-256 hashing.
- **Files / Modules Affected**: `src/agentops_toolkit/benchmark/dataset.py` (new)
- **Dependencies**: `T005`
- **Acceptance Criteria**:
  - Parses JSON arrays (`<= 50 MiB`) and streams JSONL line-by-line (`<= 1 MiB`/line).
  - Rejects duplicate `id` values, missing/empty `prompt`, invalid JSON/JSONL lines with exact line/index in `ValidationError`.
  - Computes canonical `dataset_sha256` independent of formatting whitespace.
- **Required Tests**: `tests/unit/test_dataset.py` — JSON, JSONL, whitespace-invariant hash, duplicate IDs, malformed lines, oversize rejection.
- **Definition of Done**: `mypy --strict`, `ruff`, and dataset tests pass.

### `T019` — Refactor `benchmark/` Into Runner & Safe Reports With Manifests
- **Objective**: Split monolithic `benchmark/__init__.py` into `runner.py` and `reports.py`, fix `resolved_models` bug, add `RunManifest`, repeats/variance, `SIGINT` abort, and safe escaping.
- **Files / Modules Affected**: `src/agentops_toolkit/benchmark/runner.py` (new), `src/agentops_toolkit/benchmark/reports.py` (new), `src/agentops_toolkit/benchmark/__init__.py`
- **Dependencies**: `T004`, `T010`, `T011`, `T016`, `T017`, `T018`
- **Acceptance Criteria**:
  - Executes `agents × cases × repeats` sequentially (`concurrency=1`); supports `--fail-fast` vs. error isolation (`status="partial_error"`).
  - Splits monolithic `benchmark/__init__.py` and resolves the duplicate `AgentBenchmarkSummary` type between `core` and `benchmark` (reusing `core.models.AgentBenchmarkSummary`).
  - Fixes `e968f8c` bug: records actual `resolved_models` returned by provider.
  - Computes `pass_rate`, `all_pass_rate`, `mean_score`, `std_dev_score`, `p50_latency_ms`, `p95_latency_ms`, token totals, optional user-supplied `--pricing` cost.
  - Persists immutable `RunManifest`, `benchmark`, `benchmark_items`, and `evaluations` (flush & mark `status="aborted"` on `SIGINT`).
  - `reports.py` renders `text`, `markdown`, `json`, `csv` using `escape_markdown_cell` and `escape_csv_cell`.
- **Required Tests**: `tests/unit/test_benchmark.py` — manifest determinism (`SC-004`), resolved model override, `repeats=3` variance math, partial-error continuation vs. `--fail-fast`, `SIGINT` abort flush, Markdown/CSV escaping.
- **Definition of Done**: `mypy --strict`, `ruff`, and benchmark tests pass.

### `T020` — Create Benchmark Comparison Module (`benchmark/compare.py`)
- **Objective**: Implement baseline-vs-candidate diffing, manifest mismatch warnings, and CI regression gates.
- **Files / Modules Affected**: `src/agentops_toolkit/benchmark/compare.py` (new), `src/agentops_toolkit/benchmark/reports.py`, `src/agentops_toolkit/benchmark/__init__.py`
- **Dependencies**: `T019`
- **Acceptance Criteria**:
  - Computes deltas (`pass_rate`, `mean_score`, `mean_latency_ms`, `p95_latency_ms`, `total_tokens`) and partitions case IDs into `regressed`, `improved`, `errored`, `unchanged`.
  - Warns on mismatched `dataset_sha256` / `evaluator_specs` (raises `ValidationError` under `strict_manifest=True`).
  - Evaluates `max_regression` and `max_latency_regression_pct` returning `regression_passed: bool`.
- **Required Tests**: `tests/unit/test_compare.py` — regressions, improvements, mismatch warning vs. strict failure, latency gate, report formatting.
- **Definition of Done**: `mypy --strict`, `ruff`, and compare tests pass (`SC-006`).

### `T021` — Extend `AgentOpsService` Facade (Including `replay` & `doctor`)
- **Objective**: Expose all MVP use cases through the framework-agnostic service layer without importing CLI or FastAPI.
- **Files / Modules Affected**: `src/agentops_toolkit/api/service.py`
- **Dependencies**: `T014`, `T015`, `T019`, `T020`
- **Acceptance Criteria**:
  - Reuses `evaluation.registry.build_evaluator` (removes duplicate helper).
  - Wires `build_default_registry(config)` honoring `ToolkitConfig.openai_base_url`, `allow_insecure_http`, `max_retries`.
  - Adds methods: `run_eval`, `run_benchmark`, `compare_benchmarks`, `replay_offline` (refuses `content_mode != "full"` with `ValidationError`, makes `0` provider calls), `export_runs`, `prune_runs`, `diagnose_environment` (reports env var `set: bool`, never secret values; optional Ollama probe).
  - Freeze notice added; `api/app.py` untouched (kept compiling cleanly).
- **Required Tests**: `tests/unit/test_service.py` — replay (`0` provider calls, preserves prior evaluations), doctor secret safety, compare wiring, frozen `api/app.py` smoke test still passes.
- **Definition of Done**: `mypy --strict`, `ruff`, and service tests pass (`SC-005`).

---

## Phase 4: Typer CLI, Full Verification & Documentation

### `T022` — Migrate `cli/main.py` to Typer
- **Objective**: Replace `argparse` CLI with a thin Typer wrapper over `AgentOpsService` implementing the full MVP command matrix and exit codes `0`–`5`.
- **Files / Modules Affected**: `src/agentops_toolkit/cli/main.py`, `src/agentops_toolkit/cli/__init__.py`
- **Dependencies**: `T006`, `T021`
- **Acceptance Criteria**:
  - Implements commands: `run`, `eval`, `benchmark`, `compare`, `replay`, `runs {list,show,export,prune}`, `providers list`, `doctor`.
  - Removes eager import of `agentops_toolkit.api.app` (no `fastapi`/`uvicorn` imported).
  - Strict `stdout` (data/`--json`) vs. `stderr` (logs/errors) separation.
  - Deterministic exit codes `0`–`5` per `spec.md` §9.3; graceful `SIGINT` returns `4`.
- **Required Tests**: `tests/integration/test_cli_and_api.py` (update CLI tests to Typer `CliRunner`) — test every command, `--json` parseability, stderr log separation, exit codes `0`–`5`, `SIGINT` handling.
- **Definition of Done**: `mypy --strict`, `ruff`, and CLI integration tests pass (`SC-010`).

### `T023` — Add Security Sweep, Performance Budget & Live Marker Tests
- **Objective**: Verify MVP non-functional and security criteria (`SC-001`, `SC-007`, `SC-008`, `SC-011`, `SC-012`) automatically in CI.
- **Files / Modules Affected**: `tests/integration/test_security_and_budgets.py` (new), `tests/integration/test_live_smoke.py` (new, `@pytest.mark.live`)
- **Dependencies**: `T022`
- **Acceptance Criteria**:
  - Secret sweep test injects sentinel API key/token across config, HTTP error, exception, prompt metadata, and asserts `0` occurrences across `stdout`, `stderr`, spans, SQLite rows, manifests, and exports.
  - Verifies `agentops --help` cold start `< 500 ms` and `fastapi`/`uvicorn` absent from `sys.modules`.
  - Verifies 100-case JSONL benchmark with `FakeProvider` stays `< 100 MiB` RSS.
  - Verifies default test suite completes offline in `< 10 s`.
  - Opt-in `test_live_smoke.py` marked `@pytest.mark.live` (excluded from default CI).
- **Required Tests**: The test files above executing cleanly in default `pytest`.
- **Definition of Done**: All budget and security assertions pass cleanly in CI (`SC-001`, `SC-007`, `SC-008`, `SC-011`, `SC-012`).

### `T024` — Sync User Docs, Examples & Final Release Verification
- **Objective**: Update user-facing guides, offline examples, and changelog to reflect implemented MVP commands and contracts.
- **Files / Modules Affected**: `docs/getting-started.md`, `docs/providers.md`, `docs/evaluation.md`, `CHANGELOG.md`, `examples/basic-agent/main.py`, `examples/model-comparison/main.py`, `examples/local-model/main.py`
- **Dependencies**: `T023`
- **Acceptance Criteria**:
  - Docs cover `compare`, `replay`, `runs {list,show,export,prune}`, `doctor`, `.agentops.toml`, exit codes `0`–`5`, retry/SSRF policy, and `content_mode`.
  - Offline examples execute cleanly with exit code `0`.
  - `CHANGELOG.md` updated for MVP milestone.
- **Required Tests**: Execute `examples/basic-agent/main.py`, `examples/model-comparison/main.py`, and full verification suite (`uv sync --frozen`, `ruff check .`, `ruff format --check .`, `mypy`, `pytest`).
- **Definition of Done**: Every check in `scripts/check.ps1` / `scripts/check.sh` exits `0` and CI passes on Python `3.11–3.14` (`SC-002`, `SC-014`).

---

## Dependency Order & Parallel Opportunities

```text
Phase 0: T001 ──► T002 [P]
           │
           ▼
Phase 1: T003
          ├──► T004 [P] ──► T008 [P]
          ├──► T005 [P]
          │     ├──► T006 (needs T003, T004, T005)
          │     ├──► T007
          │     │     ├──► T010 [P]
          │     │     ├──► T011 (needs T009)
          │     │     ├──► T013 [P]
          │     │     ├──► T016 (needs T008, T013)
          │     │     └──► T017 [P]
          │     └──► T018 [P]
          └──► T009 [P]

Phase 2: T012 (needs T003, T004, T006) + T013
          ├──► T014 [P] (needs T012, T013)
          └──► T015 [P] (needs T012, T013)

Phase 3: T019 (needs T004, T010, T011, T016, T017, T018)
          └──► T020 ──► T021 (needs T014, T015, T019, T020)

Phase 4: T022 (needs T006, T021) ──► T023 ──► T024
```

- **MVP Slice Checkpoint**: After `T001`–`T016` + minimal `T022` `run` command, `US-1`, `US-2`, and `US-8` already run end-to-end offline.
- **Total tasks**: `24` focused tasks (zero duplicate boilerplate tasks; `api/app.py` frozen; `ProviderRegistry`, templates, LICENSE, and scripts reused).
- **Note on `specify init --here`**: `OQ-03` (`ADR-009` Option B accepted `2026-12-25`) — keep the manually maintained `.specify/` and `specs/` structure; do not run `specify init --here` unless a concrete compatibility or functionality problem requires it.
