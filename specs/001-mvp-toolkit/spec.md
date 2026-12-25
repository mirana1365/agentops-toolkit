# Feature Specification: AgentOps Toolkit MVP (v0.1 Specification)

- **Spec ID**: `001-mvp-toolkit`
- **Feature Branch**: `001-mvp-toolkit` *(proposed; no branch created yet)*
- **Created**: 2026-12-25
- **Status**: Draft — Pending Clarification & Spec Review
- **Governing Constitution**: [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md) (`Approved v1.0.0`, ratified `2026-12-25`)
- **Related Records**: [`specs/000-foundation/spec.md`](../000-foundation/spec.md), [`docs/decisions.md`](../../docs/decisions.md)
- **Implementation Status**: Phase 0 (`T001`, `T002`) is complete, pushed, and CI-verified on Python `3.11–3.14`. Phase 1 `T003` (typed error hierarchy), `T004` (centralized security utilities), and `T005` (strict frozen Pydantic v2 models) are complete and committed (`db4bbdb`, governance `18a389a`). `T006` (Pydantic v2 `ToolkitConfig` with TOML precedence and validation-error redaction) is complete, uncommitted, and locally validated (`334 passed`; passed independent implementation and security audits; no remote CI run claimed for `T006`). Caller integration for `T004` remains pending in `T008`, `T012`, `T016`, and `T019`; `T005` deferred migration items remain tracked in `T011`, `T013`–`T016`, `T017`, and `T019`. `T007`–`T024` have not started. This document defines the complete target MVP contract.

---

## 0. MVP Limits & Explicit Out-of-Scope Boundaries

The MVP **strictly excludes**:
1. **No web dashboard**, SPA, browser extension, or frontend build toolchain (`modern-web-guidance-plugin` is intentionally unused for MVP).
2. **No distributed execution** (no queues, Celery, Redis, workers, Kubernetes, or multi-node runners).
3. **No autonomous external tool execution** (no shell, subprocess, filesystem, browser, network, or arbitrary code execution triggered by models).
4. **No complex multi-agent orchestration** (no agent graphs, swarm routers, planners, or memory servers).
5. **No mandatory cloud services** (no SaaS backends, telemetry clouds, remote databases, or auth servers).
6. **No paid API requirement for core tests** (100% of default automated tests MUST run offline with deterministic fake providers and mocked HTTP transports).
7. **No FastAPI server features in MVP core** (CLI + Python SDK are primary; per accepted `ADR-005` / `OQ-02`, existing `api/app.py` is frozen until Phase 5 while `api/service.py` remains the framework-agnostic facade).
8. **No LLM-as-judge evaluator in MVP core** (deferred to a post-MVP spec because it introduces cost, latency, and judge non-determinism).
9. **No built-in RAG, embeddings, or vector databases**.

---

## 0.5 Pre-Spec Audit: Contradictions, Ambiguities & Missing Requirements

Identified before finalizing this specification against the approved Constitution, user prompt, and existing repository commit `e968f8c`:

### Contradictions (`C-01`–`C-07`)

| ID | Contradiction | Spec Resolution |
| --- | --- | --- |
| **C-01** | Constitution mandates `uv`, `pydantic`, `httpx`, `typer`, while existing repo (`e968f8c`), `AGENTS.md`, and `README.md` mandate stdlib-only core (`dataclasses`, `urllib.request`, `argparse`). | Resolved in `ADR-002` / `OQ-01` (Accepted Option B — incremental layer-by-layer migration, validated independently). `T001` (`b6d72a2`, CI pin `5576cd6`) declared core deps, `uv.lock`, and CI; `T002` (`3c29f14`) synchronized `AGENTS.md`, `README.md`, and `docs/architecture.md` (remote CI passed on Python `3.11–3.14`). |
| **C-02** | MVP excludes dashboards and defers FastAPI as a later optional interface, yet `e968f8c` already contains `src/agentops_toolkit/api/` and `cli/main.py:13` eagerly imports it. | FastAPI/HTTP server is **excluded** from MVP requirements and acceptance criteria. Resolved in `ADR-005` / `OQ-02` (Accepted Option A — freeze `api/app.py` until Phase 5, keep `api/service.py` as facade, remove eager CLI import in `T022`). |
| **C-03** | Constitution requires *reproducible evaluations*, yet real LLMs (cloud APIs and quantized local models) are inherently non-deterministic even at `temperature=0.0`. | Split reproducibility into: (a) **strict deterministic harness reproducibility** (manifest, hashes, evaluator logic, offline replay, fake-provider tests), and (b) **best-effort LLM repeatability** (recorded model/params/seed, multi-trial variance stats). |
| **C-04** | *Zero secret leakage* vs. persisting full `prompt`/`output` for debugging and reproducibility (users may paste secrets into prompts or model outputs may echo them). | Guarantee zero leakage of **toolkit-managed credentials** (`api_key`, `Authorization`, configured secret env values, URL credentials) + best-effort regex scrubbing of common token patterns; provide opt-in content-redaction/hash-only persistence mode for sensitive prompts (`A-05`). |
| **C-05** | *Modest hardware / low resource usage* vs. unbounded HTTP responses, large datasets, raw provider JSON blobs, and growing SQLite DBs. | Define explicit byte/memory/pagination bounds, JSONL streaming, default exclusion of raw blobs from DB, and manual `prune` command (`NFR-001`–`NFR-005`). |
| **C-06** | Existing `core/models.py` includes `"tool"` in `Role` literal, while MVP forbids autonomous external tool execution. | `"tool"` role is permitted solely as a passive data label if ever loaded; **no tool-call execution loop or executor** exists in MVP, and tool-call execution requests fail closed with a typed error (`FR-012`, `SEC-007`). |
| **C-07** | Prompt requests "installed Spec Kit workflow", while repo is not yet initialized via `specify init --here` (only manual `.specify/memory/constitution.md` exists). | Spec and checklist conform strictly to `specify-cli v1.1.0`'s bundled `spec-template.md` and `checklist-template.md`. Resolved in `ADR-009` / `OQ-03` (Accepted Option B — retain manually maintained Spec Kit structure; do not run `specify init --here` unless a concrete compatibility or functionality problem requires it). |

### Ambiguities (`A-01`–`A-10`) — Marked With `[NEEDS CLARIFICATION]`

| ID | Ambiguity | Proposed MVP Default (Assumed Unless Overridden) |
| --- | --- | --- |
| **A-01** | CLI exit codes for distinct failure modes | `0` ok, `1` runtime/provider/storage error, `2` usage/validation/config error, `3` eval threshold/comparison regression failure, `4` interrupted/partial (`SIGINT`), `5` safety/policy blocked. |
| **A-02** | Cost estimation in MVP (hard-coded prices rot quickly) | Track **token counts only** in core; optional user-supplied pricing JSON file (`--pricing`) for estimates; zero hard-coded vendor pricing tables. |
| **A-03** | Dataset formats and per-case evaluator config | Support `JSON` array and streaming `JSONL` (no PyYAML dependency in MVP); allow optional per-case `evaluators` override or global suite flags. |
| **A-04** | Multi-trial pass rule when `repeats > 1` | Report **all three** aggregates (`mean_score`, `pass_rate`, `all_pass` / `pass^k`), default benchmark pass gate = `pass_rate >= threshold` (configurable). |
| **A-05** | Default storage of user prompt/output text in SQLite | Persist verbatim `prompt`/`output` by default (required for local inspection/replay), with opt-in `--content-mode hash|omit` for sensitive data. |
| **A-06** | Plain `http://` policy for Ollama vs. remote OpenAI-compatible URLs | **Resolved**: Allow `http://` automatically for loopback (`127.0.0.1`, `localhost`, `::1`); require explicit opt-in via `--allow-insecure-http` (mapped directly to `validate_outbound_url(..., allow_insecure_http=...)`, no second setting) for non-loopback `http://` endpoints (otherwise `PolicyError`, exit `5`). Always block IPv4 `169.254.0.0/16` (including IPv4-mapped IPv6) and `metadata.google.internal` (case-insensitive, trailing-dot variants) with `PolicyError` and no override in `T004`. `T004` does not globally block RFC1918 private addresses (preserving local Ollama/LAN compatibility); provider-specific/user-configurable private-destination policy is a `T012` design concern. *(see `SEC-004` and `ADR-008`)*. |
| **A-07** | Single-turn vs. multi-turn agent invocation | Core `ProviderRequest` and `BaseAgent` accept `messages: list[Message]`; MVP `PromptAgent` exposes single-turn convenience (`prompt` + optional `system_prompt`). Multi-turn memory loops deferred. |
| **A-08** | Default HTTP retry count for billed OpenAI-compatible APIs | **Resolved** (`2026-12-25`): Default `max_retries = 2` with allowed range `0..5` (implemented in `ToolkitConfig` during `T006`; `0` disables retries). Transport retry/backoff and `Retry-After` honoring remain scheduled for `T012`. |
| **A-09** | Storing `ProviderResponse.raw` in SQLite | Do **not** persist `raw` payload by default (saves disk, avoids unexpected vendor fields/secrets); opt-in `--store-raw` with key/pattern redaction. |
| **A-10** | Batch/benchmark behavior on single-case provider error | Continue remaining cases (do not abort batch), record failing case with `status="error"` and score `0.0` / `passed=False`, include error count in summary, exit non-zero if error policy triggers. |

### Missing Requirements Identified & Added (`M-01`–`M-12`)

1. **M-01**: Explicit baseline-vs-candidate **`compare`** command with regression gates and structured diff output.
2. **M-02**: Offline **`replay` / re-evaluate** workflow against persisted `AgentRun` records without re-calling model providers.
3. **M-03**: SQLite **schema versioning (`PRAGMA user_version`)**, forward-only numbered migrations, `busy_timeout`, and non-destructive upsert policy (fixing the `INSERT OR REPLACE` cascade deletion bug in `e968f8c`).
4. **M-04**: Local storage lifecycle commands: `runs list`, `runs show`, `runs export`, and `runs prune` (with `--dry-run`).
5. **M-05**: Environment diagnostic command (`agentops doctor`) validating config, DB writability, and optional Ollama reachability without printing secrets.
6. **M-06**: Explicit **sequential default** (`concurrency = 1`) in MVP benchmarks to protect modest hardware and avoid accidental rate-limit spikes.
7. **M-07**: Hard bounds on HTTP response body size, dataset record size, and regex execution safety (avoiding ReDoS on untrusted patterns).
8. **M-08**: Injection-safe **Markdown** and **CSV** report escaping (pipes/newlines; spreadsheet formula prefixes `=`, `+`, `-`, `@`).
9. **M-09**: Deterministic **configuration precedence**: CLI flags > environment variables > optional local config file (`.agentops.toml` or `[tool.agentops]` in `pyproject.toml`, **env var names only — never raw API keys**) > built-in defaults.
10. **M-10**: Event/log **schema versioning** + strict `stdout` (data/JSON) vs. `stderr` (logs/diagnostics) separation.
11. **M-11**: Graceful **`SIGINT` / cancellation handling** flushing completed batch records and recording partial benchmark status (`aborted`).
12. **M-12**: First-class exported **`FakeProvider`** (deterministic test double) so external agent authors can unit-test agents offline immediately.

---

## 1. User Scenarios & User Stories *(Spec Kit P1/P2/P3)*

### US-1 — Run a Single Agent Prompt Across Providers (Priority: P1)
As an independent AI developer, I want to run an agent prompt against a configured OpenAI-compatible API, a local Ollama model, or a deterministic fake provider using a single CLI/SDK interface, and persist the run record locally, so I can switch models without rewriting agent code.

- **Why P1**: Core value proposition — proves vendor neutrality, local-first execution, persistence, and basic observability end-to-end.
- **Independent Test**: Run `agentops run --prompt "Say ok" --provider fake --json` against a temporary SQLite DB; confirm valid JSON output on `stdout`, logs on `stderr`, exit code `0`, and persisted record retrievable via `runs show`.
- **Acceptance Scenarios**:
  1. **Given** a registered `fake` provider and fresh SQLite path, **When** the user runs `agentops run --prompt "ping" --provider fake --json`, **Then** the command exits `0`, emits valid JSON containing `run_id`, `status="ok"`, `output`, `model`, `provider_name`, `latency_ms`, `usage`, and `trace_id`, and stores exactly 1 row in `runs`.
  2. **Given** an `OpenAICompatibleProvider` configured with `OPENAI_API_KEY` and `OPENAI_BASE_URL`, **When** invoked via mocked HTTPX transport returning a valid chat-completions JSON payload, **Then** it sends `Authorization: Bearer <key>` only in the outbound header and produces a normalized `ProviderResponse` matching the `fake` provider schema with zero secret leakage in logs or DB.
  3. **Given** a local `OllamaProvider` pointing to `http://127.0.0.1:11434`, **When** invoked against a mocked `/api/chat` response, **Then** it requires no API key and maps `prompt_eval_count` and `eval_count` into normalized `TokenUsage`.
  4. **Given** an unknown provider name or missing required API key on a remote provider requiring auth, **When** executed, **Then** it fails cleanly with exit code `2` (config/validation) or `1` (auth) and a secret-free actionable message on `stderr`.

### US-2 — Unit-Test Agents Offline Without Network or Paid Keys (Priority: P1)
As a researcher or open-source contributor, I want to inject a deterministic `FakeProvider` or `httpx.MockTransport` into any agent or provider, so my automated tests run fast, offline, and free in CI.

- **Why P1**: Required by Constitution Principle #5 and MVP limit ("no paid API requirement for core tests").
- **Independent Test**: Execute `pytest` with network disabled / unset API keys; verify all default tests pass deterministically.
- **Acceptance Scenarios**:
  1. **Given** a custom agent subclass accepting `ModelProvider`, **When** tested with `FakeProvider` configured with static responses or a responder callable, **Then** the test asserts exact outbound messages, token counts, and error handling without network sockets.
  2. **Given** a scripted failure sequence in `FakeProvider` (e.g., `ProviderRateLimitError` then success), **When** executed, **Then** retry/error recording behaves identically to HTTP providers.

### US-3 — Evaluate Runs Reproducibly Against Versioned Datasets (Priority: P1)
As a student or ML engineer, I want to evaluate an agent over a JSON or JSONL dataset using deterministic evaluators (`exact_match`, `contains`, `regex`, `json_valid`, `latency_threshold`, or custom `Evaluator`), saving a complete `RunManifest`, so every score can be audited and reproduced.

- **Why P1**: Reproducible evaluation is the core differentiator over ad-hoc prompt scripts.
- **Independent Test**: Run `agentops eval --dataset tests/fixtures/eval_dataset.json --provider fake --db tmp.db --json` twice; verify identical `dataset_sha256`, `evaluator_specs`, `average_score`, and `pass_rate`.
- **Acceptance Scenarios**:
  1. **Given** a valid JSON or JSONL dataset with `id`, `prompt`, and `expected`, **When** evaluated, **Then** the system computes SHA-256 of canonical dataset bytes, runs every configured evaluator, stores runs + evaluation reports + manifest atomically, and outputs summary stats.
  2. **Given** duplicate `id` values or malformed JSONL line in a dataset, **When** loaded, **Then** validation fails fast before any provider call with exit code `2`, naming the offending line/index.
  3. **Given** an evaluator threshold (e.g., `--min-pass-rate 0.8`), **When** actual `pass_rate` is `0.5`, **Then** all results are still persisted, JSON summary is emitted, and CLI exits with code `3`.

### US-4 — Benchmark & Compare Two or More Providers / Agents Side-by-Side (Priority: P2)
As a developer evaluating trade-offs between a cloud model and a local Ollama model, I want to benchmark multiple providers on the same dataset (optionally with `repeats > 1`) and compare baseline vs. candidate runs (`agentops compare`), so I can quantify accuracy, latency, token usage, and regressions.

- **Why P2**: Builds directly on US-1 and US-3; essential for "comparing" goal.
- **Independent Test**: Run `agentops benchmark` with `fake-a` and `fake-b` (`repeats=3`), then run `agentops compare <baseline_id> <candidate_id> --format markdown`; verify delta table, per-case regressions, and variance metrics.
- **Acceptance Scenarios**:
  1. **Given** two providers and a 10-case dataset with `--repeats 3`, **When** benchmarked, **Then** `AgentBenchmarkSummary` records the **resolved** model actually invoked (fixing `e968f8c` drift), `total_cases`, `total_trials`, `passed_cases`, `pass_rate`, `all_pass_rate`, `mean_score`, `std_dev_score`, `mean_latency_ms`, `p50_latency_ms`, `p95_latency_ms`, `error_count`, and total prompt/completion tokens.
  2. **Given** a provider fails on case 4 of 10, **When** benchmarking without `--fail-fast`, **Then** cases 5–10 still execute, case 4 is stored with `status="error"`, `error_count=1`, and the benchmark completes with partial-error status flagged.
  3. **Given** two stored benchmark IDs with matching `dataset_sha256`, **When** `agentops compare` runs with `--max-regression 0.05`, **Then** it outputs deltas (`pass_rate`, `mean_score`, `p95_latency_ms`, `total_tokens`), lists newly failing case IDs, and exits `3` if regression exceeds threshold (or warns clearly if `dataset_sha256` differs).

### US-5 — Replay / Re-Evaluate Stored Runs Offline (Priority: P2)
As a researcher who updates an evaluation rubric, I want to re-run evaluators on previously persisted `AgentRun` records without calling any model provider again, so evaluation iteration is free, fast, and deterministic.

- **Why P2**: Strengthens reproducibility and zero-cost iteration.
- **Independent Test**: Execute `agentops replay --benchmark <id> --evaluator exact_match --db tmp.db`; confirm `0` outbound provider calls and new evaluation rows attached without overwriting prior evaluations.
- **Acceptance Scenarios**:
  1. **Given** a stored benchmark or run ID with stored outputs, **When** `agentops replay` executes with a new evaluator suite, **Then** new `EvaluationReport` rows are appended linked to a new `RunManifest` referencing the source run/benchmark IDs, while previous evaluations remain intact.
  2. **Given** a run persisted with `--content-mode hash|omit`, **When** `replay` is attempted on it, **Then** the CLI exits `2` explaining output content was not retained.

### US-6 — Inspect, Export, and Prune Local Runs & Traces (Priority: P2)
As a solo developer on modest hardware, I want to list, inspect, export (JSON/JSONL/CSV/Markdown), and prune local SQLite runs, evaluations, and trace spans, so I can debug failures and keep disk usage bounded.

- **Why P2**: Required for local monitoring without a web dashboard.
- **Independent Test**: Populate SQLite with 20 runs, run `runs list --limit 5`, `runs show <id> --json`, `runs export --format csv`, and `runs prune --older-than 0d --dry-run` followed by actual prune.
- **Acceptance Scenarios**:
  1. **Given** runs exist with associated evaluations and spans, **When** `runs show <id> --json` runs, **Then** it returns run metadata, evaluations, and correlated spans sharing `trace_id`.
  2. **Given** an LLM output starts with `=CMD|...` or contains `|` and newlines, **When** exported to CSV or Markdown, **Then** output is safely escaped against spreadsheet formula injection and broken Markdown tables.
  3. **Given** `runs prune --older-than 30d --dry-run`, **When** executed, **Then** it reports exact row counts eligible for deletion without deleting any data; without `--dry-run`, it deletes matching runs and cascades only within that prune scope, then reports deleted counts.

### US-7 — Diagnose Local Environment & Provider Configuration (Priority: P3)
As a new user or student setting up AgentOps Toolkit, I want to run `agentops doctor` to verify Python version, DB path writability, config precedence, presence (never values!) of provider env vars, and optional Ollama connectivity.

- **Why P3**: Reduces onboarding friction and supports solo-maintainer support load.
- **Independent Test**: Run `agentops doctor --db <tmp>/ok.db --json` offline; verify output reports `OPENAI_API_KEY: "set"` or `"unset"` (never its value) and reports Ollama status cleanly without crashing if Ollama is stopped.
- **Acceptance Scenarios**:
  1. **Given** `OPENAI_API_KEY="sk-test-secret"`, **When** `agentops doctor --json` runs, **Then** output contains `"set": true` and **never** contains `"sk-test-secret"` or any prefix of it.
  2. **Given** `--check-ollama` is passed while Ollama is unreachable, **When** `doctor` runs, **Then** it times out cleanly within configured timeout and reports `"reachable": false` with actionable guidance.

### US-8 — Fail Closed on Unsafe Configuration & Disallowed Tool Execution (Priority: P1)
As a security-conscious user, I want the toolkit to reject unsafe URLs, block secret leakage in logs/errors, refuse unexpected cross-origin credential forwarding, and refuse any autonomous tool execution attempt by default.

- **Why P1**: Security-by-design is a non-negotiable Constitution invariant.
- **Independent Test**: Run negative security tests with `file://` URLs, non-loopback `http://` URLs (without opt-in), redirect responses from mocked servers, embedded `Bearer sk-...` strings in errors, and mock responses containing `tool_calls`.
- **Acceptance Scenarios**:
  1. **Given** an OpenAI-compatible provider with `base_url="http://remote.example/v1"` and no `--allow-insecure-http`, **When** initialized or invoked, **Then** it raises `PolicyError` (exit code `5`).
  2. **Given** a provider HTTP response returns `302` redirect to another origin, **When** `follow_redirects` is disabled (default), **Then** the redirect is not followed and no `Authorization` header leaves the original host.
  3. **Given** a provider returns a payload containing `tool_calls`, **When** processed in MVP, **Then** the toolkit **never** executes any tool; it records metadata flag `tool_calls_ignored=true` (or raises `PolicyError` if strict mode requested) and logs a redacted warning.

### Edge Cases
- Empty/whitespace-only prompt or `system_prompt` → `ValidationError` (exit `2`) for empty user prompt; empty `system_prompt` treated as `None`.
- Unicode, RTL (Persian/Arabic), emoji, and multi-megabyte prompt/output strings → valid UTF-8 preservation across Pydantic, HTTPX, SQLite, JSON, Markdown, and CSV.
- Missing `usage` object in third-party OpenAI-compatible responses → `usage_reported=false`, token counts set to `0` (distinguished from genuinely zero tokens).
- `max_tokens=0` or negative `temperature` / `timeout_seconds <= 0` → rejected immediately via Pydantic validation (`ValidationError`).
- `SIGINT` received mid-benchmark → finish/cancel current HTTP request cleanly, flush all completed runs/evaluations, mark benchmark `status="aborted"`, exit code `4`.
- SQLite DB locked by another process → retry up to `busy_timeout_ms` (default `5000`), then raise `StorageError` cleanly without stack trace.
- Corrupt/truncated SQLite file or incompatible future `user_version` → fail fast with `StorageError` and clear message (never silently drop/recreate user data).
- Dataset containing `expected: null` (open-ended prompt) with `ExactMatchEvaluator` → evaluator returns `passed=False`, `score=0.0`, `reason="Missing expected value"` (does not crash).
- Regex evaluator given a pattern with invalid syntax → fails validation at load time (exit `2`); pattern causing excessive backtracking or timeout is guarded/rejected (`SEC-005`).
- Clock skew / identical `created_at` timestamps → SQLite deterministic ordering uses `(created_at DESC, rowid DESC)`.

---

## 2. Functional Requirements

### Core & Configuration
- **FR-001**: System MUST validate all core domain objects (`Message`, `TokenUsage`, `ProviderRequest`, `ProviderResponse`, `AgentRun`, `EvaluationResult`, `EvaluationReport`, `BenchmarkCase`, `BenchmarkSummary`, `RunManifest`, `ToolkitConfig`) using Pydantic v2 models with strict validation constraints (no silent coercion of invalid types).
- **FR-002**: System MUST resolve configuration in strict precedence order: CLI flags > environment variables (`AGENTOPS_*`, `OPENAI_*`, `OLLAMA_*`) > optional local config file > defaults. TOML source selection is strictly `explicit config_path > .agentops.toml > pyproject.toml [tool.agentops]` with **replace-not-merge** semantics (first matching source replaces lower-priority TOML sources; explicit `pyproject.toml` without `[tool.agentops]` yields defaults without falling back to `.agentops.toml`). `ToolkitConfig.from_env()` loads environment variables and defaults only (does not load ambient TOML); `ToolkitConfig.load()` applies full precedence (CLI `None` values are omitted while `False`/`0` override).
- **FR-003**: TOML config files MUST NOT accept literal secret keys matching `api_key`, `token`, `password`, or `secret` (case-insensitive, hyphens normalized to underscores, checked recursively across nested tables and arrays); encountering a prohibited key MUST raise a generic `ConfigurationError` without echoing the key name or value. Only the exact root-level key `api_key_env` (at TOML root or `[tool.agentops]` in `pyproject.toml`, not nested/array/hyphenated/uppercase variants) is exempt and accepts only an environment-variable name. Direct `ToolkitConfig(...)` / `model_validate(...)` raises native `pydantic.ValidationError`, while `load()` and `from_env()` translate validation, TOML decode, UTF-8 decode, and `OSError` failures into `ConfigurationError` without leaking untrusted `err["loc"]` keys, raw values, file contents, or OS error details.
- **FR-004**: System MUST maintain a `schema_version` field on serialized run, manifest, evaluation, benchmark, and JSON-log outputs (starting at `"1.0"`).

### Provider Abstraction
- **FR-005**: All model backends MUST conform to a common `ModelProvider` protocol exposing `name`, `default_model`, `capabilities`, and `generate(request: ProviderRequest) -> ProviderResponse`.
- **FR-006**: MVP MUST ship three built-in providers: `OpenAICompatibleProvider`, `OllamaProvider`, and `FakeProvider` (deterministic test double; alias/migration note for existing `MockProvider`).
- **FR-007**: `ProviderRegistry` MUST register, lookup, list, and prevent accidental overwrite unless `replace=True`.
- **FR-008**: Every HTTP provider MUST accept an injected `httpx.BaseTransport` (e.g., `httpx.MockTransport`) for deterministic offline testing.
- **FR-009**: Providers MUST normalize provider-specific response fields (`choices[0].message.content`, `message.content`, `usage`, `prompt_eval_count`/`eval_count`, resolved `model`, optional `finish_reason`, optional `system_fingerprint`) into `ProviderResponse`, tracking `usage_reported: bool`.
- **FR-010**: Providers MUST map HTTP/network/parsing failures into a unified typed error hierarchy (`FR-038`).

### Agent Execution Lifecycle
- **FR-011**: System MUST provide `BaseAgent` (abstract interface accepting injected `ModelProvider`) and `PromptAgent` (convenience agent supporting `system_prompt`, `model` override, `temperature`, `max_tokens`, optional `seed`, and `metadata`).
- **FR-012**: Autonomous external tool execution MUST be disabled in MVP. Any model response containing tool/function call directives MUST NOT be executed; it is either recorded passively (`tool_calls_ignored=true`) or rejected with `PolicyError` when `--strict-no-tools` is active.
- **FR-013**: `AgentRunner` MUST execute agents through the defined lifecycle (§5), measuring wall-clock latency via `time.perf_counter()`, capturing trace spans, recording metrics/structured logs, handling exceptions without crashing batch flows, and persisting the `AgentRun`.
- **FR-014**: `AgentRunner` MUST record the **resolved** model returned by the provider (or requested override model on error, falling back to `provider.default_model`).

### Evaluation & Benchmarking
- **FR-015**: Evaluation MUST be composable via `EvaluationSuite` running any sequence of objects conforming to the `Evaluator` protocol (`name`, `version`, `config`, `evaluate(run, case) -> EvaluationResult`).
- **FR-016**: MVP MUST include five built-in deterministic evaluators: `exact_match`, `contains`, `regex`, `json_valid` (with optional `required_keys`), and `latency_threshold`.
- **FR-017**: `DatasetLoader` MUST support both JSON array files and streaming JSONL files, validate required fields (`prompt`), reject duplicate `case_id` values, enforce max file/record size bounds, and compute canonical `dataset_sha256`.
- **FR-018**: Every evaluation and benchmark execution MUST produce and persist an immutable `RunManifest` (§6.3).
- **FR-019**: `BenchmarkRunner` MUST execute cases **sequentially by default** (`concurrency=1`) across supplied agents/providers, supporting configurable `repeats >= 1` and optional `--fail-fast`.
- **FR-020**: `BenchmarkSummary` MUST compute `total_cases`, `total_trials`, `passed_cases`, `error_count`, `pass_rate`, `all_pass_rate`, `mean_score`, `std_dev_score`, `mean_latency_ms`, `p50_latency_ms`, `p95_latency_ms`, `prompt_tokens`, `completion_tokens`, and `total_tokens`.
- **FR-021**: System MUST support **offline `replay`** (`agentops replay`): re-running a new `EvaluationSuite` against persisted `AgentRun` records (when output content was retained) without invoking any provider.
- **FR-022**: System MUST support **baseline-vs-candidate `compare`** (`agentops compare`): computing metric deltas, identifying newly passing/failing/errored case IDs, warning on mismatched `dataset_sha256`, and enforcing optional `--max-regression` / `--max-latency-regression-pct` gates.
- **FR-023**: System MUST support exporting benchmark and comparison reports in `text`, `markdown`, `json`, and `csv` formats with injection-safe escaping (`M-08`).
- **FR-024**: Cost estimation, if requested via `--pricing <path>`, MUST use only user-supplied per-model rates; missing models yield `estimated_cost_usd=null` rather than guesses. `[NEEDS CLARIFICATION: confirm A-02]`

### Observability & Events
- **FR-025**: System MUST emit structured newline-delimited JSON logs (`StructuredLogger`) conforming to the event schema in §7, strictly targeting `stderr` so `stdout` stays clean for CLI output / `--json`.
- **FR-026**: System MUST record in-memory execution spans (`Tracer` / `Span` with `trace_id`, `span_id`, `parent_span_id`, `start_ns`, `duration_ms`, `status`, redacted `attributes`, redacted `error`) and optionally persist run-linked spans in SQLite.
- **FR-027**: System MUST collect counters and timing observations (`MetricsCollector`) per `(agent, provider, model, status)` for run totals, retries, errors, latency, and token usage.

### SQLite Persistence
- **FR-028**: System MUST persist runs, evaluations, benchmarks, manifests, and optional spans in local SQLite (`sqlite3`, stdlib) using **100% parameterized SQL queries**.
- **FR-029**: SQLite backend MUST enable `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000` (configurable), and `PRAGMA journal_mode = WAL` for file-backed DBs.
- **FR-030**: SQLite backend MUST track schema version via `PRAGMA user_version` and apply numbered forward-only migrations inside transactions; encountering a DB version newer than supported MUST raise `StorageError` without modifying data.
- **FR-031**: `AgentRun` and `RunManifest` records MUST be **immutable** (reject silent overwrite / prohibit `INSERT OR REPLACE` on `runs` so evaluations cannot be cascade-deleted).
- **FR-032**: System MUST support `runs list`, `runs show`, `runs export` (`json`/`jsonl`/`csv`), and `runs prune --older-than <duration>` (supporting `--dry-run`).

### CLI
- **FR-033**: CLI MUST be built with **Typer** as a thin layer over core services, exposing: `run`, `eval`, `benchmark`, `compare`, `replay`, `runs {list,show,export,prune}`, `providers list`, and `doctor`.
- **FR-034**: Every read/execution command MUST support `--json` emitting a single valid JSON object (or array where documented) to `stdout` with zero log contamination.
- **FR-035**: CLI MUST return deterministic documented exit codes (`0`–`5`, §9.3). `[NEEDS CLARIFICATION: confirm A-01]`
- **FR-036**: CLI MUST handle `SIGINT` gracefully during `eval`/`benchmark`, persisting completed records, marking benchmark `status="aborted"`, and exiting `4`.
- **FR-037**: Core CLI modules MUST NOT eagerly import optional extras (`fastapi`, `uvicorn`).

### Error Handling & Retries
- **FR-038**: All domain failures MUST raise typed subclasses of `ToolkitError` (§10.1) with structured error codes and secret-free messages.
- **FR-039**: HTTP providers MUST implement bounded retry with exponential backoff + jitter + `Retry-After` cap for transient failures (§10.2), configurable via `max_retries` (`0..5`, default `2`; `0` disables retries — `A-08` resolved `2026-12-25`, transport execution in `T012`).

### Security & Secrets
- **FR-040**: System MUST validate outbound HTTP URLs (`http`/`https` only, non-empty host, no embedded `user:pass@` credentials in logged/persisted URLs, no query strings in error labels).
- **FR-041**: Non-loopback `http://` endpoints MUST be rejected with `PolicyError` unless explicit opt-in (`--allow-insecure-http`, mapped directly to `validate_outbound_url(..., allow_insecure_http=...)` with no second independent setting) is provided.
- **FR-042**: HTTP client MUST set `follow_redirects=False` by default so `Authorization` headers cannot be silently forwarded cross-origin.
- **FR-043**: Secret redaction MUST scrub both sensitive mapping keys **and** sensitive string patterns (configured secret values, `Bearer <tok>`, common key prefixes) across logs, spans, `AgentRun.error`, and CLI error messages.
- **FR-044**: System MUST enforce configurable upper bounds on HTTP response bytes (default `10 MiB`), stored output characters (default `1 MiB` with explicit `truncated=true` flag), and dataset file size (default `50 MiB` for JSON array; streamed for JSONL).
- **FR-045**: `ProviderResponse.raw` MUST NOT be persisted to SQLite unless `--store-raw` is explicitly enabled (and then redacted first). `[NEEDS CLARIFICATION: confirm A-09]`
- **FR-046**: Untrusted `prompt`/`output` values exported to Markdown/CSV MUST be escaped against table breakage and formula injection (`M-08`).

---

## 3. Non-Functional Requirements

| ID | Category | Requirement & Measurable Target |
| --- | --- | --- |
| **NFR-001** | Startup Latency | `agentops --help` and `agentops providers list` cold start `< 500 ms` on a typical laptop CPU (no optional extra imports, no network calls). |
| **NFR-002** | Memory Footprint | Idle RSS of CLI running a 100-case JSONL benchmark with `FakeProvider` `< 100 MiB` (constant streaming buffer for JSONL; no full-DB loads into RAM). |
| **NFR-003** | Hardware Compatibility | Runs cleanly on Python `3.11+` (CI matrix `3.11–3.14`), 2 CPU cores, 4 GB RAM, no GPU, no Docker, Linux/macOS/Windows. |
| **NFR-004** | Reliability / Offline | 100% of default `pytest` suite runs offline in `< 10 s` with zero API keys and zero external daemons. |
| **NFR-005** | Storage Bounds | Default SQLite WAL file + `busy_timeout=5000 ms`; single run overhead (excluding prompt/output bytes) `< 2 KB` avg; `runs prune` reclaims logical rows and supports optional `--vacuum`. |
| **NFR-006** | Maintainability | Core runtime dependencies limited to `pydantic`, `httpx`, `typer` (+ their transitive deps) and stdlib `sqlite3`. Zero ORMs, brokers, or JS toolchains. |
| **NFR-007** | Type Safety | `mypy --strict` passes with `0` errors across `src/agentops_toolkit`. |
| **NFR-008** | Code Quality | `ruff check .` and `ruff format --check .` pass with `0` issues in CI. |
| **NFR-009** | Determinism | Re-running `eval`/`benchmark` with `FakeProvider` produces byte-identical normalized scores, hashes, and manifest configs (excluding volatile `run_id`/`timestamp`/`latency_ms`). |
| **NFR-010** | Security Hygiene | Zero hardcoded secrets in repo; automated redaction unit tests verify `0` occurrences of test secrets across logs, spans, exceptions, DB rows, and `--json` stdout. |
| **NFR-011** | Observability Overhead | Tracing + metrics + structured JSON logging add `< 2 ms` median overhead per `AgentRunner.run()` call on `FakeProvider`. |
| **NFR-012** | Dependency Reproducibility | `uv.lock` committed and CI validates `uv sync --frozen` (`ADR-003` / `OQ-04` implemented in `T001` [`b6d72a2`], `setup-uv` pinned in `5576cd6`, and remote CI verified on Python `3.11–3.14`). |

---

## 4. Provider Abstraction Requirements

### 4.1 Common Interface (`ModelProvider` Protocol)
```text
ModelProvider:
  name: str                      # unique registry identifier (e.g., "openai", "ollama", "fake")
  default_model: str             # fallback model name when request.model is None
  capabilities: ProviderCapabilities
      supports_seed: bool
      supports_system_role: bool
      supports_usage: bool
      requires_auth: bool
      is_local: bool
  generate(request: ProviderRequest) -> ProviderResponse
```
- **Invariant**: Providers MUST be stateless across calls (except `FakeProvider` recording call history for tests) and MUST NOT mutate `request`.
- **Invariant**: `ProviderRequest` fields: `messages: tuple[Message, ...]`, `model: str | None`, `temperature: float` (`0.0 <= t <= 2.0`), `max_tokens: int | None` (`> 0`), `seed: int | None`, `timeout_seconds: float | None` (`> 0`), `metadata: dict[str, Any]`.
- **Invariant**: `ProviderResponse` fields: `content: str`, `model: str` (actual returned model or resolved request model), `provider: str`, `usage: TokenUsage`, `usage_reported: bool`, `latency_ms: float`, `finish_reason: str | None`, `system_fingerprint: str | None`, `tool_calls_ignored: bool`, `truncated: bool`, `raw: dict[str, Any] | None`.

### 4.2 Required MVP Providers
1. **`OpenAICompatibleProvider`**:
   - Target endpoint: `{base_url.rstrip("/")}/chat/completions`.
   - Reads key from `api_key` argument or env var specified by `api_key_env` (default `OPENAI_API_KEY`); honors `ToolkitConfig.openai_base_url` (fixes existing `cli/main.py:68` gap).
   - Handles compatible dialects (OpenAI, vLLM, LiteLLM, LM Studio, OpenRouter-style gateways): tolerates missing `usage` (`usage_reported=false`), missing `system_fingerprint`, missing `finish_reason`; rejects missing/empty `choices` or non-string `message.content` with `ProviderResponseError`.
   - Sends `seed` only if set and non-null.
   - `repr()` and error messages MUST exclude `api_key` and `extra_headers` values.
2. **`OllamaProvider`**:
   - Target endpoint: `{base_url.rstrip("/")}/api/chat`, `stream: false`.
   - Default `base_url`: `http://127.0.0.1:11434` (loopback HTTP allowed without extra flag).
   - Maps `temperature` → `options.temperature`, `max_tokens` → `options.num_predict`, `seed` → `options.seed`.
   - Maps `prompt_eval_count` / `eval_count` → `TokenUsage` (`usage_reported=true` when either field is present).
   - Requires no API key (`requires_auth=False`, `is_local=True`).
3. **`FakeProvider` (Deterministic Test Provider)**:
   - Supports exact-prompt map, callable responder, scripted error sequence (for retry tests), configurable simulated latency, optional `seed`-independent repeatability, and call-recording list.
   - Publicly exported so external developers can unit-test agents independently.

### 4.3 Provider Contract Test Matrix (Mandatory for Every Provider)
Every HTTP provider MUST pass an offline `httpx.MockTransport` suite covering:
1. Valid response with usage
2. Valid response without usage (`usage_reported=false`)
3. Request payload & header verification (including `Authorization` isolation)
4. Model override propagation (`request.model` wins over `default_model`)
5. HTTP `401`/`403` (auth error, non-retryable, secret-free message)
6. HTTP `429` (rate limit, retryable with `Retry-After`)
7. HTTP `500`/`502`/`503` (server error, retryable up to `max_retries`)
8. Timeout & connection failure mapping
9. Malformed / non-JSON / non-object / empty `choices` / missing `content`
10. Oversized response body rejection (`> max_response_bytes`)
11. HTTP `302` redirect blocked (no cross-origin auth header leak)
12. Response containing `tool_calls` (never executed; flagged `tool_calls_ignored=true`)

---

## 5. Agent Execution Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Validating: runner.run(agent, prompt, metadata)
    Validating --> Failed: ValidationError / PolicyError
    Validating --> TracingStarted: valid request
    TracingStarted --> InvokingProvider: agent.invoke(messages)
    InvokingProvider --> Retrying: transient error & attempts left
    Retrying --> InvokingProvider: backoff elapsed
    InvokingProvider --> Normalizing: ProviderResponse
    InvokingProvider --> Failed: ProviderError / Timeout / Cancelled
    Normalizing --> SafetyCheck: redact & check tool_calls / size caps
    SafetyCheck --> Completed: ok
    SafetyCheck --> Failed: PolicyError (strict mode)
    Completed --> Persisting: emit telemetry & save AgentRun
    Failed --> Persisting: emit telemetry & save error AgentRun
    Persisting --> [*]
```

### Lifecycle Rules
1. **Input validation**: Validate non-empty user prompt, valid metadata types (JSON-serializable), and content-retention mode before starting network IO.
2. **Trace context**: Create or inherit `trace_id` and start root span `agent.run` (`parent_span_id` populated when invoked inside a benchmark/eval span).
3. **Provider invocation**: Record monotonic start timestamp (`time.perf_counter()`). Child span `provider.generate` captures attempt count, provider name, requested model, retry delays, and final status.
4. **Safety & normalization**: Enforce output-size truncation (`truncated=true`), check/flag `tool_calls` without executing them, apply secret scrubbing to errors/logs/attributes (and raw payload if `--store-raw`).
5. **Run record creation**: Always construct an immutable `AgentRun` whether outcome is `ok`, `error`, or `cancelled`. Never lose error timing or token usage if partially available.
6. **Telemetry & persistence**: Emit structured log event (`stderr`), update `MetricsCollector`, persist `AgentRun` (respecting `content_mode`: `full` | `hash` | `omit`) and optional spans to SQLite.
7. **Deterministic error return**: `AgentRunner.run()` captures provider/runtime errors into `AgentRun(status="error", error=sanitized)` instead of crashing batch loops; `ValidationError` and `ConfigurationError` fail fast before execution (except inside batch error isolation where configured). `KeyboardInterrupt` flushes current record as `status="cancelled"` and re-raises for batch-level graceful exit.

---

## 6. Evaluation & Benchmarking Requirements

### 6.1 Built-in Deterministic Evaluators
All implement `Evaluator` (`name`, `version`, `config: dict[str, Any]`, `evaluate(run, case) -> EvaluationResult`):

| Name | Behavior | Config Options | Score |
| --- | --- | --- | --- |
| `exact_match` | Normalized string equality against `case.expected` | `strip=True`, `case_sensitive=False`, `collapse_whitespace=False` | `1.0` or `0.0` |
| `contains` | Checks all required substrings + `case.expected` | `substrings: list[str]`, `case_sensitive=False` | `matched / total` |
| `regex` | Searches output for pattern (bounded safety guard) | `pattern: str \| None`, `flags: list[str]` | `1.0` or `0.0` |
| `json_valid` | Parses output as JSON; validates optional top-level keys | `required_keys: list[str]` | `1.0` or `present / required` |
| `latency_threshold` | Checks `run.latency_ms <= max_latency_ms` | `max_latency_ms: float >= 0` | `1.0` or `0.0` |

- Error runs (`run.status != "ok"`) receive `passed=False`, `score=0.0`, `reason="run_status=<status>"` by default so execution failures cannot accidentally pass (e.g., empty output matching a negative check).

### 6.2 Dataset Schema (JSON & JSONL)
Each case object:
- `id` *(optional string; defaults to `case-{index:04d}`; MUST be unique across dataset)*
- `prompt` *(required non-empty string)*
- `expected` *(optional string or null)*
- `metadata` *(optional JSON object; default `{}`)*
- `evaluators` *(optional list of evaluator overrides — `[NEEDS CLARIFICATION: confirm A-03]`)*
- Canonical `dataset_sha256` computed over normalized UTF-8 JSON bytes of parsed cases so formatting whitespace does not falsely trigger drift warnings.

### 6.3 Reproducibility `RunManifest`
Persisted immutably for every `eval`, `benchmark`, and `replay` execution:
- `manifest_id` (UUID hex), `schema_version` (`"1.0"`), `kind` (`"eval" | "benchmark" | "replay"`)
- `created_at` (UTC ISO-8601)
- `dataset_name`, `dataset_sha256`, `case_count`
- `source_manifest_id` (populated only for `replay`)
- `evaluator_specs`: list of `{name, version, config}`
- `agent_configs`: list of `{agent_name, provider_name, requested_model, resolved_models, system_prompt_sha256, temperature, max_tokens, seed}`
- `repeats`, `concurrency` (`1` in MVP), `content_mode`, `retry_policy`
- `environment`: `{toolkit_version, python_version, platform, git_commit_sha | null}`
- **No secrets, no API keys, no raw `base_url` query strings/credentials.**

### 6.4 Benchmarking, Variance & Comparison
- **Benchmark execution**: Runs `agents × cases × repeats` sequentially by default (`concurrency=1`).
- **Statistics per agent**: `total_cases`, `total_trials`, `passed_cases` (trial-level + case-level), `error_count`, `pass_rate`, `all_pass_rate` (`pass^k`), `mean_score`, `std_dev_score` (population std dev for `repeats > 1`, `0.0` for `repeats == 1`), `mean_latency_ms`, `p50_latency_ms`, `p95_latency_ms`, token totals, optional user-priced cost estimate.
- **Comparison (`compare`)**:
  - Compares `baseline_benchmark_id` vs. `candidate_benchmark_id`.
  - Emits warnings if `dataset_sha256`, `evaluator_specs`, or `repeats` differ (and fails with exit `2` if `--strict-manifest` is passed).
  - Computes per-metric deltas (`candidate - baseline`) and partitions case diffs into `regressed` (pass→fail), `improved` (fail→pass), `errored`, and `unchanged`.
  - Enforces optional CI gates: `--max-regression <delta>` and `--max-latency-regression-pct <pct>` → exit `3` if breached.

---

## 7. Event & Logging Model

### 7.1 Structured Log Schema (Newline-Delimited JSON on `stderr`)
Every record MUST contain:
```json
{
  "schema_version": "1.0",
  "timestamp": "2026-12-25T00:00:00.000000+00:00",
  "level": "INFO",
  "logger": "agentops_toolkit",
  "event": "agent_run_completed",
  "trace_id": "...",
  "span_id": "...",
  "run_id": "..."
}
```
- **Stream discipline**: Logs **always** write to `stderr` (or configured file/stream); `stdout` is strictly reserved for primary command output (`--json` MUST parse with `json.loads()`).

### 7.2 Standard Event Taxonomy
| Event | Level | Key Fields |
| --- | --- | --- |
| `provider_request_started` | `DEBUG` | `provider`, `model`, `attempt`, `message_count`, `endpoint` (host+path only) |
| `provider_request_retry` | `WARNING` | `provider`, `model`, `attempt`, `error_code`, `delay_ms` |
| `provider_request_completed` | `DEBUG` | `provider`, `model`, `status_code`, `latency_ms`, `total_tokens` |
| `provider_request_failed` | `WARNING` | `provider`, `model`, `error_code`, `retryable`, `error` (redacted) |
| `tool_calls_ignored` | `WARNING` | `run_id`, `provider`, `model`, `count` *(never tool arguments if untrusted)* |
| `agent_run_completed` | `INFO` | `run_id`, `agent_name`, `provider`, `model`, `status`, `latency_ms`, `total_tokens`, `truncated` |
| `agent_run_failed` | `ERROR` | `run_id`, `agent_name`, `provider`, `model`, `error_code`, `error` (redacted) |
| `benchmark_started` | `INFO` | `benchmark_id`, `manifest_id`, `agent_count`, `case_count`, `repeats` |
| `benchmark_completed` | `INFO` | `benchmark_id`, `status` (`ok`/`partial_error`/`aborted`), `duration_ms`, `error_count` |
| `storage_migration_applied` | `INFO` | `from_version`, `to_version`, `db_path` |
| `storage_pruned` | `INFO` | `deleted_runs`, `deleted_benchmarks`, `dry_run` |
| `security_policy_blocked` | `WARNING` | `policy`, `reason` (redacted) |

### 7.3 Correlation & Trace Spans
- Root spans created for `benchmark.run` / `eval.run`; child spans `agent.run` → `provider.generate` (plus `eval.suite`).
- Propagate `trace_id` and `parent_span_id` across all nested records.
- Default `log_level`: `INFO` (configurable via `--log-level` or `AGENTOPS_LOG_LEVEL`: `DEBUG|INFO|WARNING|ERROR`).

---

## 8. SQLite Persistence Requirements

### 8.1 Engine & Reliability Configuration
- Driver: Python stdlib `sqlite3` (no ORM).
- Required PRAGMAs on every connection:
  - `PRAGMA foreign_keys = ON;`
  - `PRAGMA busy_timeout = <ms>;` (default `5000`)
  - `PRAGMA journal_mode = WAL;` (file-backed DBs only; skip for `:memory:`)
- **All SQL queries MUST be parameterized** (zero f-string/format interpolation of values or user identifiers).
- File DBs opened via context-managed connection wrapper; parent directory created automatically (`0o755` dir, restrictive permissions encouraged where supported).

### 8.2 Logical Schema (`user_version = 1`)
```mermaid
erDiagram
    MANIFESTS ||--o{ BENCHMARKS : describes
    MANIFESTS ||--o{ EVALUATIONS : describes
    BENCHMARKS ||--o{ BENCHMARK_ITEMS : contains
    RUNS ||--o{ BENCHMARK_ITEMS : links
    RUNS ||--o{ EVALUATIONS : evaluated_by
    RUNS ||--o{ SPANS : traced_by

    MANIFESTS {
        text manifest_id PK
        text schema_version
        text kind
        text dataset_sha256
        text source_manifest_id
        text payload_json
        text created_at
    }
    BENCHMARKS {
        text benchmark_id PK
        text manifest_id FK
        text status
        text summary_json
        text created_at
    }
    RUNS {
        text run_id PK
        text agent_name
        text provider_name
        text model
        text requested_model
        text content_mode
        text prompt
        text prompt_sha256
        text output
        text output_sha256
        real latency_ms
        int prompt_tokens
        int completion_tokens
        int usage_reported
        text status
        text error_code
        text error
        int truncated
        int tool_calls_ignored
        text trace_id
        text created_at
        text metadata_json
        text raw_json
    }
    BENCHMARK_ITEMS {
        int id PK
        text benchmark_id FK
        text case_id
        int trial_index
        text run_id FK
    }
    EVALUATIONS {
        text evaluation_id PK
        text run_id FK
        text manifest_id FK
        int passed
        real average_score
        text results_json
        text created_at
    }
    SPANS {
        text span_id PK
        text trace_id
        text parent_span_id
        text run_id FK
        text name
        real duration_ms
        text status
        text error
        text attributes_json
        int start_time_ns
    }
```
- **Indexes**: `runs(created_at DESC)`, `runs(agent_name)`, `runs(provider_name)`, `runs(trace_id)`, `evaluations(run_id)`, `benchmark_items(benchmark_id)`, `spans(trace_id)`, `manifests(dataset_sha256)`.
- **Immutability**: `runs` and `manifests` use plain `INSERT` (never `INSERT OR REPLACE`) so attempting to overwrite an existing `run_id` raises `StorageError` and **cannot** cascade-delete evaluations (fixes `e968f8c` bug in `storage/sqlite.py:102`).
- **Migrations**: Sequential forward-only SQL migrations keyed by `PRAGMA user_version` (each migration runs in a single transaction). Upgrading an existing `e968f8c` `user_version = 0` DB creates backup guidance / non-destructive additive migration or explicit error if incompatible.
- **Pruning**: `runs prune --older-than <Nd|Nh>` deletes unreferenced/older runs (and cascaded evaluations/spans/benchmark_items) inside a transaction; optional `--keep-latest N` and `--dry-run`. Clean up orphan `benchmarks`/`manifests` when no `benchmark_items` or `evaluations` reference them.

---

## 9. CLI Requirements

### 9.1 Command Matrix (`agentops`, built with Typer)

| Command | Purpose | Key Options |
| --- | --- | --- |
| `agentops run` | Execute one prompt against a provider | `--prompt`, `--provider`, `--model`, `--system`, `--agent`, `--temperature`, `--max-tokens`, `--seed`, `--content-mode`, `--store-raw`, `--json` |
| `agentops eval` | Evaluate agent over JSON/JSONL dataset | `--dataset`, `--provider`, `--evaluator` (repeatable), `--min-pass-rate`, `--repeats`, `--fail-fast`, `--pricing`, `--content-mode`, `--json` |
| `agentops benchmark` | Compare ≥1 providers over shared dataset | `--cases`, `--providers` (comma/repeat), `--evaluator` (repeatable), `--repeats`, `--fail-fast`, `--format {text,markdown,json,csv}`, `--out`, `--pricing`, `--json` |
| `agentops compare` | Diff baseline vs. candidate benchmark IDs | `BASELINE_ID CANDIDATE_ID`, `--max-regression`, `--max-latency-regression-pct`, `--strict-manifest`, `--format {text,markdown,json,csv}`, `--out` |
| `agentops replay` | Re-evaluate stored runs/benchmark offline | `--benchmark ID \| --run ID`, `--evaluator` (repeatable), `--min-pass-rate`, `--json` |
| `agentops runs list` | List recent stored runs | `--limit` (default `20`), `--agent`, `--provider`, `--status`, `--json` |
| `agentops runs show` | Inspect single run + evaluations + spans | `RUN_ID`, `--json` |
| `agentops runs export` | Export runs to file/stdout | `--format {json,jsonl,csv}`, `--out`, `--agent`, `--since` |
| `agentops runs prune` | Delete old stored runs safely | `--older-than`, `--keep-latest`, `--dry-run`, `--vacuum`, `--yes` |
| `agentops providers list` | List registered providers & capabilities | `--json` |
| `agentops doctor` | Inspect environment/config/DB safely | `--check-ollama`, `--json` |

### 9.2 Global Options & Configuration Precedence
- Global flags: `--db PATH`, `--config PATH`, `--log-level {DEBUG,INFO,WARNING,ERROR}`, `--allow-insecure-http`, `--strict-no-tools`, `--max-retries INT`, `--timeout FLOAT`, `--version`.
- Precedence: `CLI flags > Environment variables > Config file (.agentops.toml / [tool.agentops]) > Built-in defaults`.
- `stdout` receives command output only; `stderr` receives structured logs and error messages.

### 9.3 Exit Code Contract `[NEEDS CLARIFICATION: confirm A-01]`
| Code | Meaning |
| --- | --- |
| `0` | Success (all checks/thresholds met) |
| `1` | Runtime, provider, HTTP, or storage error |
| `2` | CLI usage, config, dataset, or input validation error |
| `3` | Evaluation threshold or comparison regression gate failed |
| `4` | Interrupted by `SIGINT` (partial results flushed) |
| `5` | Security/policy refusal (e.g., disallowed insecure URL or `--strict-no-tools` trigger) |

---

## 10. Error Handling & Retry Policies

### 10.1 Typed Error Hierarchy (`ToolkitError` base)
- `ConfigurationError` (malformed URL, missing host, unsupported scheme, bad config file, raw secret in config, invalid timeout) → code `CONFIG_ERROR`, exit `2`
- `ValidationError` (invalid prompt, malformed dataset, duplicate case ID, invalid regex) → code `VALIDATION_ERROR`, exit `2`
- `PolicyError` (disallowed non-loopback HTTP, blocked link-local/metadata destination, blocked redirect, `--strict-no-tools` violation, response too large) → code `POLICY_ERROR`, exit `5`
- `NotFoundError` (unknown provider, missing run/benchmark/manifest ID) → code `NOT_FOUND`, exit `2` (or `1` on API later)
- `StorageError` (DB locked after timeout, corrupt DB, incompatible schema version, immutable overwrite attempt) → code `STORAGE_ERROR`, exit `1`
- `ProviderError` base:
  - `ProviderAuthError` (`401`, `403`) — **not retryable**
  - `ProviderRateLimitError` (`429`) — **retryable**
  - `ProviderServerError` (`500`, `502`, `503`, `504`) — **retryable** (`500` optionally retryable; see table)
  - `ProviderTimeoutError` (connect/read/write timeout) — **retryable**
  - `ProviderConnectionError` (DNS/TCP reset) — **retryable**
  - `ProviderBadRequestError` (`400`, `404`, `422`) — **not retryable**
  - `ProviderResponseError` (invalid JSON, missing `choices`/`message.content`, schema mismatch) — **not retryable**

### 10.2 Retry & Backoff Policy *(A-08 resolved `2026-12-25`; config default/range in `T006`, transport execution in `T012`)*
- Default `max_retries = 2` (configurable `0..5`; `0` disables retries completely).
- Eligible: `429`, `502`, `503`, `504`, `httpx.ConnectError`, `httpx.ReadTimeout`, `httpx.RemoteProtocolError` (never `400/401/403/404/422` or malformed JSON).
- Backoff formula: `min(max_delay_s, base_delay_s * 2^(attempt-1)) + uniform(0, jitter_s)` with `base_delay_s=0.5`, `max_delay_s=10.0`, `jitter_s=0.25`.
- `Retry-After` header (seconds or HTTP-date): honored when present and `<= max_retry_after_s` (default `30.0s`); if larger, fail immediately with `ProviderRateLimitError` (do not stall a local CLI indefinitely).
- Every retry emits `provider_request_retry` warning log with sanitized details and records `attempt_count` on the span.
- Batch error isolation: `--fail-fast` aborts on first provider error; default continues remaining cases and marks benchmark `status="partial_error"`.

---

## 11. Security & Secrets Management

### 11.1 Controls
- **SEC-001 (Credential Handling)**: API keys loaded only via environment variables or explicit runtime constructor args; never stored in `.agentops.toml`, SQLite, manifests, traces, `repr()`, logs, or Git.
- **SEC-002 (Two-Layer Secret Redaction)**:
  1. Key-based redaction for mappings matching `api_key`, `apikey`, `authorization`, `password`, `secret`, `token`, `cookie`, `set_cookie` (exempting exact token-count keys: `prompt_tokens`, `completion_tokens`, `total_tokens`).
  2. Value-based scrubbing replacing exact known secret strings passed to the logger/runner plus regex patterns (`Bearer\s+[A-Za-z0-9._\-+/=]+` case-insensitive, and `(?<![A-Za-z0-9])sk-[A-Za-z0-9_\-]{12,}`) with `[REDACTED]`. Other provider-specific secret formats require explicit secret registration via `secrets`. *(Implemented in `core/security.py` during `T004`, uncommitted; caller integration remains pending in `T008`, `T012`, `T016`, and `T019`.)*
- **SEC-003 (Error & URL Sanitization)**: HTTP error messages include only `scheme://host:port/path` (strip `user:pass@` userinfo and `?query=...` string) and HTTP status code; never include full request headers or raw response body by default.
- **SEC-004 (Transport / SSRF / Redirects)**:
  - Only `http` and `https` schemes with a non-empty host allowed (malformed URL, missing host, or unsupported scheme raises `ConfigurationError`).
  - Non-loopback `http://` rejected with `PolicyError` unless explicit `--allow-insecure-http` opt-in is given (mapped directly to `validate_outbound_url(..., allow_insecure_http=...)`; no second independent setting).
  - `httpx` client uses `follow_redirects=False` by default (prevents credential forwarding across origins and redirect-based SSRF).
  - Complete IPv4 link-local range (`169.254.0.0/16`, after normalizing IPv4-mapped IPv6 addresses) and `metadata.google.internal` (case-insensitive, trailing-dot variants normalized) are always rejected with `PolicyError`, with no override in `T004` (even when `allow_insecure_http=True`).
  - `T004` must not globally block RFC1918 private addresses (preserving local Ollama/LAN compatibility), but this does not automatically authorize every private destination for every provider; provider-specific and user-configurable destination policy remains a `T012` design concern.
  - Stdlib-only `core/security.py` does **not** perform DNS resolution and does **not** claim DNS-rebinding protection. In `T012`, the connection **MUST** be bound to the validated destination so that DNS resolution changes or rebinding cannot bypass the SSRF policy; if the selected HTTPX architecture cannot guarantee this, use an explicitly documented fail-closed approach.
  - Non-mapped IPv6 link-local addresses, IPv6 cloud metadata destinations, and alternative numeric IP encodings are outside the verified `T004` baseline and **MUST** be explicitly evaluated in `T012`.
  - Caller integration of `core/security.py` remains pending in `T008`, `T012`, `T016`, and `T019`; this does not imply full end-to-end SSRF or DNS-rebinding protection is active today.
  - Explicit connect/read/write/pool timeouts required on every request (`> 0`).
- **SEC-005 (Resource & Parser Bounds)**:
  - HTTP response body limit default `10 MiB` (reject before full unbounded buffering).
  - Stored output limit default `1 MiB` (truncate with `truncated=true`).
  - Dataset JSON file limit default `50 MiB` (JSONL streamed line-by-line with per-line limit `1 MiB`).
  - Regex evaluator rejects invalid regex at init and caps match input length (or guards catastrophic backtracking via documented linear-time safety guidance/limit).
- **SEC-006 (Output/Report Escaping)**: Escape `|` and newlines in Markdown cells; neutralize CSV spreadsheet formula prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`) with a leading `'` when exporting CSV.
- **SEC-007 (No Autonomous Tool Execution)**: MVP provides zero shell/subprocess/filesystem/network/code tool execution. Tool-call payloads from models are never invoked. Any future tool-execution feature requires a separate ratified security spec (explicit opt-in, allowlist, schema validation, timeout, sandbox, audit log).
- **SEC-008 (Optional Content Privacy)**: `--content-mode hash|omit` allows persisting SHA-256 hashes (or empty marker) instead of raw prompt/output text for sensitive workloads.
- **SEC-009 (Safe Config Files)**: `.agentops.toml` and `pyproject.toml [tool.agentops]` are parsed with stdlib `tomllib` (no code execution / no `eval`), translating `TOMLDecodeError`, `UnicodeDecodeError`, and `OSError` safely to `ConfigurationError`, recursively rejecting prohibited secret-bearing keys (exempting only exact root-level `api_key_env`) with a generic error message, and never executing hooks. `ToolkitConfig` performs no outbound URL, DNS, or SSRF validation at config-load time; outbound transport protections remain `T012`.

---

## 12. Testing & Acceptance Criteria

### 12.1 Test Strategy & Mandatory Test Suites
All default tests run under `pytest` with **zero network access**, **zero API keys**, and **zero live Ollama requirement**:
1. **Unit tests (`tests/unit/`)**:
   - Core Pydantic validation, config precedence, config-file secret rejection, error codes
   - `FakeProvider` determinism & scripted failures
   - All 5 built-in evaluators (pass/fail/partial/null/error-run/invalid-regex cases)
   - Dataset loader (JSON, JSONL, duplicate IDs, malformed lines, SHA-256 canonicalization, size limits)
   - Secret redaction (key-based + value-based + nested dicts + `repr()` + exception scrubbing + token-count exemption)
   - Report formatters (text, Markdown escaping, CSV formula neutralization, JSON)
   - Benchmark aggregation (`mean`, `std_dev`, `p50`, `p95`, `pass_rate`, `all_pass_rate`, resolved model override) & `compare` regression math
   - Tracing spans, correlation IDs, `MetricsCollector` thread safety, `stderr`-only logging
2. **Contract tests (`tests/contract/`)**:
   - Full 12-case `httpx.MockTransport` matrix (§4.3) run against **both** `OpenAICompatibleProvider` and `OllamaProvider`
   - Retry/backoff + `Retry-After` cap tests with injected sleep clock (zero real waiting in CI!)
   - Redirect blocking, oversized response rejection, `http://` loopback vs. remote rejection, metadata IP blocking, `tool_calls` refusal
3. **Persistence tests (`tests/unit/test_storage.py` & migration tests)**:
   - Parameterized SQL injection safety (agent name, prompt, run ID with SQL payloads)
   - Immutability / non-cascade check (attempting to re-insert existing `run_id` raises `StorageError` and leaves evaluations untouched)
   - `PRAGMA user_version` forward migrations and future-version refusal
   - `busy_timeout` behavior under concurrent connections, `prune --dry-run` vs. real prune, `content_mode` (`full`/`hash`/`omit`)
4. **Integration tests (`tests/integration/`)**:
   - End-to-end Typer CLI (`CliRunner`) for every command: `run`, `eval`, `benchmark`, `compare`, `replay`, `runs {list,show,export,prune}`, `providers list`, `doctor`
   - Exit codes `0`–`5` verified explicitly
   - `--json` stdout parses strictly with `json.loads()` while logs stay on `stderr`
   - Graceful `SIGINT` abort flushes partial batch and marks `status="aborted"`
   - Cold-start CLI check & zero eager `fastapi`/`uvicorn` import verification
5. **Opt-in live smoke tests (`@pytest.mark.live`, excluded from default CI)**:
   - Manual verification against real Ollama or OpenAI-compatible gateway when explicitly run (`pytest -m live`).

### 12.2 Measurable Success Criteria (`SC-001`–`SC-014`)
- **SC-001**: 100% of default `pytest` suite passes offline in `< 10 s` with `0` skipped core tests and zero API keys set.
- **SC-002**: `mypy --strict`, `ruff check .`, and `ruff format --check .` pass with `0` errors across Python `3.11–3.14`.
- **SC-003**: Both `OpenAICompatibleProvider` and `OllamaProvider` pass all 12 contract test cases via `httpx.MockTransport`.
- **SC-004**: Running `eval` or `benchmark` twice with `FakeProvider` yields identical `dataset_sha256`, `evaluator_specs`, `agent_configs`, `pass_rate`, and `mean_score`.
- **SC-005**: `replay` re-evaluates a stored 10-case benchmark offline with `0` outbound provider calls and preserves previous evaluation rows untouched.
- **SC-006**: `compare` accurately reports deltas and exits `3` whenever a candidate regression exceeds `--max-regression` or `--max-latency-regression-pct`.
- **SC-007**: `0` test secrets (`sk-test-...`, `Bearer ...`, header values) appear in captured `stdout`, `stderr`, spans, SQLite rows, manifests, or exported reports across the security test suite.
- **SC-008**: Attempted remote plain `http://`, link-local/metadata destination (`169.254.0.0/16` or `metadata.google.internal`, incl. normalized IPv4-mapped IPv6 / case-insensitive / trailing-dot variants), cross-origin redirect, or `tool_calls` execution fails closed with exit code `5` (or flagged ignored with `0` executions).
- **SC-009**: Re-inserting an existing `run_id` raises `StorageError` and leaves `evaluations` count unchanged (`100%` preservation).
- **SC-010**: Every CLI command supporting `--json` produces valid JSON on `stdout` (`json.loads` succeeds) with `0` log lines mixed into `stdout`.
- **SC-011**: `agentops --help` completes in `< 500 ms` without importing `fastapi` or `uvicorn`.
- **SC-012**: 100-case JSONL benchmark with `FakeProvider` stays `< 100 MiB` RSS.
- **SC-013**: `runs prune --dry-run` deletes `0` rows; actual prune deletes only eligible rows and keeps remaining data intact.
- **SC-014**: Every feature PR updates documentation (`docs/` + CLI `--help`) and includes unit/integration tests before merge.

### 12.3 Requirements Traceability Matrix
| User Story | Primary FRs | Success Criteria | Verification Layer |
| --- | --- | --- | --- |
| US-1 (Run across providers) | FR-001, FR-004–010, FR-013–014, FR-033–035, FR-037 | SC-003, SC-010, SC-011 | Unit + Contract + Integration |
| US-2 (Offline agent tests) | FR-006, FR-008, FR-011 | SC-001, SC-003 | Unit + Contract |
| US-3 (Reproducible evals) | FR-015–018, FR-028–031 | SC-004, SC-009 | Unit + Persistence + Integration |
| US-4 (Benchmark & compare) | FR-019–020, FR-022–024, FR-036 | SC-004, SC-006, SC-012 | Unit + Integration |
| US-5 (Offline replay) | FR-021, FR-031 | SC-005 | Unit + Integration |
| US-6 (Inspect/export/prune) | FR-023, FR-025–027, FR-032, FR-046 | SC-010, SC-013 | Unit + Persistence + Integration |
| US-7 (Doctor diagnostics) | FR-002–003, FR-033, FR-043 | SC-007, SC-010 | Unit + Integration |
| US-8 (Security fail-closed) | FR-012, FR-038–045 | SC-007, SC-008 | Unit + Contract + Security |

---

## Key Entities

- **Message**: Single chat turn (`role`, `content`).
- **TokenUsage**: Prompt/completion/total counts plus `usage_reported`.
- **ProviderRequest / ProviderResponse**: Normalized vendor-neutral LLM call boundary.
- **AgentRun**: Immutable record of one agent execution (identifiers, model info, content or hash, latency, usage, status, sanitized error, trace ID).
- **DatasetCase**: Single prompt/expected/metadata record loaded from JSON/JSONL.
- **EvaluationResult / EvaluationReport**: Single-evaluator verdict and suite aggregate linked to a `run_id` and `manifest_id`.
- **RunManifest**: Immutable reproducibility snapshot for `eval`, `benchmark`, or `replay`.
- **Benchmark / BenchmarkSummary / ComparisonReport**: Aggregated multi-provider results, variance stats, and baseline-vs-candidate deltas.
- **Span / LogEvent**: Correlated execution timing and structured JSONL telemetry record.

## Assumptions

- Target users run Python `3.11+` locally on Windows, Linux, or macOS with modest hardware and no required GPU/Docker/cloud accounts.
- `uv` is the primary development/CI dependency manager while standard PEP 621 `pyproject.toml` keeps `pip install` working.
- Accepted baseline governance (`docs/decisions.md`, `2026-12-25`): `ADR-002` / `OQ-01` (Option B — incremental layer-by-layer migration, validated independently), `ADR-005` / `OQ-02` (Option A — freeze `api/app.py` until Phase 5, keep `api/service.py` facade), `ADR-009` / `OQ-03` (Option B — retain manually maintained Spec Kit structure; do not run `specify init --here` unless needed), and `ADR-003` / `OQ-04` (`uv.lock` and `uv`-based CI implemented in `T001` [`b6d72a2`], `setup-uv` pinned to `v10.4.2` SHA in `5576cd6`, pushed, and remote CI passed on Python `3.11–3.14`; `T002` [`3c29f14`] synchronized `AGENTS.md`, `README.md`, and `docs/architecture.md` and passed remote CI on Python `3.11–3.14`).
- Optional FastAPI, LLM-as-judge, streaming responses, multi-turn agent loops, tool execution, and any web UI are deferred beyond MVP.
- `A-06` and `A-08` are resolved (see `ADR-008`, `SEC-004`, and `docs/decisions.md`); proposed defaults for `A-01`–`A-05`, `A-07`, `A-09`, and `A-10` remain open to maintainer override prior to locking this spec from `Draft` to `Approved`.
