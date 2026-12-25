# Architecture & Project Decisions Log

All architectural and process decisions for **AgentOps Toolkit** are recorded here.
Statuses: `Accepted` (confirmed by project brief), `Proposed` (recommended default awaiting approval), `Open` (needs maintainer choice), `Deferred` (intentionally postponed).

---

## 1. Architecture Decision Records (ADRs)

### ADR-001: Local-First, Vendor-Neutral Core & Spec-First Workflow
- **Status**: `Accepted` (Constitution v1.0.0 ratified `2026-12-25`)
- **Context**: Target users are independent developers, researchers, students, and OSS contributors running on modest hardware with minimal maintenance overhead.
- **Decision**: Keep core logic vendor-neutral and local-first using Spec Kit specification-first development. No production feature starts without a reviewed spec, tests, and docs.
- **Consequences**: Slightly slower initial setup, lower long-term rework, cleaner contributor onboarding.

### ADR-002: Reconciling Existing Stdlib Scaffold With Pydantic + HTTPX + Typer
- **Status**: `Accepted` *(Option B — incremental architectural migration, decided `2026-12-25`; see `OQ-01`)*
- **Context**: Existing commit `e968f8c` implements `v0.1.0` using stdlib only (`dataclasses`, `urllib.request`, `argparse`) and `AGENTS.md` states "stdlib only". The approved Constitution mandates **Python 3.11+**, **uv**, **Pydantic**, **HTTPX**, **Typer**, **SQLite**, **Pytest**, **Ruff**, **Mypy**. Core dependencies were declared in `T001`.
- **Decision**: Adopt **Option B (incremental architectural migration)**. Each architectural layer (errors/security → models/config/protocols → observability/storage → HTTPX/providers/agents → evaluation/benchmark/service → Typer CLI) MUST be implemented, tested, and validated independently (`ruff`, `mypy`, `pytest`) before moving to the next layer.
- **Rationale**: Keeps diffs small, reviewable, and easy for a solo maintainer to verify and roll back per layer without breaking the working vertical slice mid-migration.
- **Options Considered**:
  - Option A: Single-PR big-bang migration (rejected — larger blast radius, harder review/rollback).
  - **Option B (Chosen)**: Incremental layer-by-layer migration with independent validation after each layer.
  - Option C: Keep core stdlib-only (rejected — conflicts with approved Constitution v1.0.0).
- **Consequences**: Temporary coexistence of old and new layers during Phases 1–4 is expected and must stay green after every task (`T003`–`T022`). `AGENTS.md`, `README.md`, and `docs/architecture.md` were synchronized in `T002` (`3c29f14`).

### ADR-003: `uv` + Committed `uv.lock` for Reproducible Dependency Management
- **Status**: `Accepted` *(Implemented in `T001` [`b6d72a2`], `setup-uv` pinned to `v10.4.2` SHA in `5576cd6`, pushed, and remote CI passed on Python `3.11–3.14` — see `OQ-04`)*
- **Context**: `uv 0.13.8` is installed locally; `T001` (`b6d72a2`) generated `uv.lock` (37 resolved packages) and updated `.github/workflows/ci.yml` to run `uv sync --frozen --extra api --extra dev` + `uv lock --check`, and `5576cd6` pinned `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` (`v10.4.2`).
- **Decision**: Adopt `uv` as the primary dev/CI package manager with a committed `uv.lock`, keeping standard PEP 621 `pyproject.toml` so downstream `pip install` users remain supported.
- **Consequences**: Deterministic CI and contributor environments; small diff churn when upgrading deps.

### ADR-004: Initial Model Providers (OpenAI-Compatible + Ollama)
- **Status**: `Accepted` (Constitution v1.0.0 ratified `2026-12-25`)
- **Context**: Need cloud + local coverage without vendor SDK bloat.
- **Decision**: First-class providers are `OpenAICompatibleProvider` (`/chat/completions`) and `OllamaProvider` (`/api/chat`), plus deterministic `MockProvider` (or renamed `FakeProvider`) for offline testing, all behind a common `ModelProvider` protocol.
- **Consequences**: Broad gateway coverage (OpenAI, vLLM, LiteLLM, LM Studio, local Ollama); no vendor SDKs required. Additional native APIs (e.g., Anthropic Messages API) deferred until Phase 5+.

### ADR-005: Optional FastAPI Interface Status
- **Status**: `Accepted` *(Option A — freeze existing FastAPI app until Phase 5, decided `2026-12-25`; see `OQ-02`)*
- **Context**: Constitution v1.0.0 and Spec 001 designate FastAPI as a later optional interface, while `e968f8c` already created `src/agentops_toolkit/api/` (`AgentOpsService` + `create_app()`) under the optional `[api]` extra.
- **Decision**: **Freeze `src/agentops_toolkit/api/app.py`** and defer all FastAPI feature/endpoint work until the designated future phase (Phase 5). Do not expand the HTTP API surface during MVP foundation work. Retain `src/agentops_toolkit/api/service.py` as the framework-agnostic orchestration facade for CLI and SDK, and remove the eager `agentops_toolkit.api` import from `cli/main.py` during `T022`.
- **Rationale**: Preserves existing working code and smoke test without wasting MVP maintenance bandwidth or prematurely taking on auth/CORS/rate-limiting scope.
- **Options Considered**:
  - **Option A (Chosen)**: Keep `api/service.py`; freeze `api/app.py` with zero new MVP endpoints; remove eager CLI import in `T022`.
  - Option B: Delete `api/app.py` now and recreate in Phase 5 (rejected — discards working code unnecessarily).
  - Option C: Expand FastAPI alongside CLI during MVP (rejected — conflicts with scope limits).
- **Consequences**: Keep `api/app.py` passing its existing smoke test when `service.py` evolves, without adding new endpoints, schemas, or API features until Phase 5.

### ADR-006: SQLite Persistence With Explicit Migrations & Non-Destructive Upserts
- **Status**: `Proposed` *(see OQ-05)*
- **Context**: `storage/sqlite.py` uses `CREATE TABLE IF NOT EXISTS` with no schema versioning, no `busy_timeout`, and `INSERT OR REPLACE` (which silently cascades deletes onto `evaluations` via `ON DELETE CASCADE`).
- **Decision**: Use stdlib `sqlite3` (no ORM), WAL mode for file DBs, `PRAGMA busy_timeout`, `PRAGMA user_version` forward-only numbered migrations, and explicit non-destructive insert/update semantics (immutable runs preferred).
- **Consequences**: Safe upgrades across releases without adding Alembic/SQLAlchemy weight.

### ADR-007: Reproducible Evaluation & Benchmark Manifests
- **Status**: `Proposed` *(see OQ-06)*
- **Context**: Current `benchmark/` does not record dataset hashes, evaluator configs/versions, generation params, or environment versions, and `benchmark/__init__.py:190` records `default_model` instead of an overridden model.
- **Decision**: Every evaluation/benchmark execution emits an immutable manifest capturing dataset SHA-256 hash, evaluator names/configs/versions, resolved model & provider identifiers, generation parameters (`temperature`, `max_tokens`, optional `seed`), `system_prompt` hash, toolkit version, Python version, optional git commit SHA, and UTC timestamp.
- **`T005` Model Implementation Status (uncommitted, locally validated `2026-12-25` — no remote CI run claimed)**:
  - All 14 domain/reproducibility models and SHA-256 helpers are implemented in `core/models.py` (with adversarial review and audit-fix pass; `tests/unit/test_core.py`: `109 passed`, full suite: `229 passed`, `ruff check`/`format`, `mypy src`, and `git diff --check` passed).
  - Verified model contracts: Pydantic v2 `ConfigDict(extra="forbid", frozen=True, strict=True)` (shallow immutability only; nested dicts/lists remain mutable in place); JSON array deserialization handled via `model_validate_json()` (`model_validate()` remains strict on `tuple` fields); `ComparisonReport.metric_deltas` rejects non-finite floats (`NaN`, `+inf`, `-inf`); `canonical_json_sha256()` sets `allow_nan=False`; `AgentBenchmarkSummary` enforces all five cross-field invariants (`total_tokens == prompt_tokens + completion_tokens`, `passed_cases <= total_trials`, `error_count <= total_trials`, `passed_cases + error_count <= total_trials`, `p50_latency_ms <= p95_latency_ms`); `AgentRun.run_id` rejects `""`; `DatasetCase.id` is optional (`None` valid) and rejects `""` when supplied; `EvaluationReport.evaluation_id` and `created_at` remain temporarily nullable until `T011`/`T017`.
  - Deferred migration obligations remain open in `T011` (v1 `AgentRun` persistence, `cancelled` status and `hash`/`omit` `content_mode` round-trips, `EvaluationReport` identity/timestamp persistence, storage tests), `T013`–`T016` (accurate `usage_reported` reporting in providers and `AgentRunner`), `T017` (`EvaluationReport` identity/timestamp generation and required-field semantics), and `T019` (duplicate `AgentBenchmarkSummary` type between `core` and `benchmark`).
- **Consequences**: Enables honest comparisons and regression checks; supports multi-trial repeats for stochastic LLMs.

### ADR-008: Security Baseline (Secrets, HTTP, Tool Execution, Reports)
- **Status**: `Proposed` *(`T004` URL/SSRF, error classification, and helper API baseline clarified below; `T006` config contract and `A-08` recorded below; remaining transport/policy items stay open under `OQ-08` and `OQ-10`)*
- **Context**: `observability/logging.py` only redacts mapping keys (not secrets embedded in strings/exceptions); `providers/http.py` lacks redirect/size/SSRF rules; external tool execution has no policy spec.
- **Decision**:
  1. Redact sensitive keys **and** scrub common secret patterns (`Bearer ...`, known key prefixes, configured provider key values) in log/error/trace strings.
  2. Enforce explicit timeouts, `http`/`https` schemes, controlled redirects (no silent credential forwarding across origins), max response byte limit, and documented SSRF posture for remote vs. local Ollama URLs.
  3. Keep external tool execution **disabled** until a dedicated safety ADR/spec is approved.
  4. Escape untrusted values when generating Markdown/CSV reports.
- **`T004` Clarifications (`core/security.py`, approved `2026-12-25`)**:
  - **Error classification**: Malformed URLs, missing hosts, and unsupported schemes raise `ConfigurationError`; security policy violations (disallowed non-loopback `http://`, blocked link-local/metadata destinations) raise `PolicyError`.
  - **SSRF baseline**: Block the complete IPv4 `169.254.0.0/16` link-local range and `metadata.google.internal` (case-insensitive, trailing-dot variants normalized); normalize IPv4-mapped IPv6 addresses before checking blocked destinations.
  - **RFC1918 private addresses**: `T004` must not globally block RFC1918 private addresses, preserving local Ollama/LAN compatibility. This does not automatically authorize every private destination for every provider; provider-specific and user-configurable destination policy remains a `T012` design concern.
  - **Metadata override & HTTP option consistency**: No metadata endpoint override in `T004`; metadata and `169.254.0.0/16` destinations remain blocked even when `allow_insecure_http=True`. CLI `--allow-insecure-http` maps directly to the `allow_insecure_http` argument of `validate_outbound_url()` (do not introduce a second independent setting).
  - **DNS rebinding & connection-time binding (`T012`)**: Do not claim DNS-rebinding protection in stdlib-only `core/security.py`. In `T012`, the connection **MUST** be bound to the validated destination so that DNS resolution changes or rebinding cannot bypass the SSRF policy; if the selected HTTPX architecture cannot guarantee this, use an explicitly documented fail-closed approach.
  - **Public API**:
    - `scrub_text(text: str, *, secrets: Collection[str] | None = None) -> str`
    - `redact_mapping(fields: Mapping[str, Any], *, secrets: Collection[str] | None = None) -> dict[str, Any]` (recursively handles mappings, lists, and tuples while preserving list/tuple structure)
    - `validate_outbound_url(url: str, *, allow_insecure_http: bool = False) -> str` (returns the validated original URL string)
    - `truncate_output(text: str, max_chars: int = 1_048_576) -> tuple[str, bool]`
- **Implementation Status (`T003`/`T004`, uncommitted, locally validated `2026-12-25`)**:
  - `T003` (`core/errors.py`, `core/__init__.py`, `tests/unit/test_core.py`: `47 passed`) and `T004` (`core/security.py`, additive exports in `core/__init__.py`, `tests/unit/test_security.py`: `98 passed`) pass full local checks (`167 passed`, `ruff check`/`format`, `mypy` across 34 source files, `git diff --check`).
  - **Remaining limits & obligations**: `validate_outbound_url()` performs no DNS resolution and provides no DNS-rebinding protection; `T012` must bind outbound connections to the validated destination (or implement and document an explicitly fail-closed HTTPX approach); non-mapped IPv6 link-local addresses, IPv6 cloud metadata destinations, and alternative numeric IP encodings are outside the verified `T004` baseline and must be explicitly evaluated in `T012`; RFC1918 private addresses are not globally blocked in `T004` (provider-specific/user-configurable destination policy remains a `T012` concern); `scrub_text()` covers supplied secret values, `Bearer` tokens, and the `sk-` pattern (other provider-specific formats require explicit secret registration); caller integration remains pending in `T008`, `T012`, `T016`, and `T019`.
- **`T006` Configuration Contract & Implementation Status (`core/config.py`, uncommitted, locally validated `2026-12-25` — no remote CI run claimed)**:
  - Implemented in `core/config.py`, additive `LogLevel` export in `core/__init__.py`, one-line assertion update in `tests/unit/test_core.py`, and `tests/unit/test_config.py` (`105 passed`; full suite: `334 passed`, `ruff check`/`format`, `mypy --strict src` [34 source files], `git diff --check`; passed independent implementation and security audits).
  - **Contract**: `ConfigDict(extra="forbid", frozen=True, strict=True)`; `load()` applies `CLI > environment > TOML > defaults` with replace-not-merge source selection (`explicit config_path > .agentops.toml > pyproject.toml [tool.agentops]`; explicit `pyproject.toml` without `[tool.agentops]` returns defaults without falling back to `.agentops.toml`); `from_env()` loads environment + defaults only (does not load ambient TOML); CLI `None` values are omitted while `False`/`0` override; 6 preserved + 6 new `AGENTOPS_*` env vars (no `AGENTOPS_CONFIG`/`AGENTOPS_CONFIG_PATH`); `A-08` resolved as `max_retries = 2` default with allowed range `0..5`.
  - **Secret & error boundaries**: Recursive TOML check rejects keys matching `api_key`, `token`, `password`, `secret` (case-insensitive, hyphens normalized to underscores) with a generic message (no key name echoed); exempts only exact root-level `api_key_env` (at TOML root or `[tool.agentops]` in `pyproject.toml`, rejecting nested, array-of-table, hyphenated, and uppercase variants); `cookie`/`set_cookie` remain outside the TOML prohibited-key list. Direct `ToolkitConfig(...)` / `model_validate(...)` retains native `pydantic.ValidationError`; `load()` and `from_env()` translate validation, `TOMLDecodeError`, `UnicodeDecodeError`, and `OSError` failures into `ConfigurationError` without leaking untrusted `err["loc"]` keys (`extra_forbidden` → `unknown configuration key`, `invalid_key` → `invalid configuration key`, unknown segments → `<unknown>`), raw values (`include_input=False`), file contents, or OS error details.
  - **No DNS/SSRF validation in `T006`**: `ToolkitConfig` performs no outbound URL, DNS, or SSRF checks at config-load time; `ADR-008` remains `Proposed`, `OQ-08` remains `Partially Resolved`, and `T012` remains responsible for outbound URL validation, DNS-binding/fail-closed rebinding protection, non-mapped IPv6/alternative numeric IP evaluation, RFC1918 destination policy, `follow_redirects=False`, `10 MiB` cap, and HTTP retry execution.
- **Consequences**: Strong default security posture with minimal complexity.

### ADR-009: Spec Kit Initialization Strategy
- **Status**: `Accepted` *(Option B — keep manually maintained Spec Kit structure, decided `2026-12-25`; see `OQ-03`)*
- **Context**: `specify-cli v1.1.0` is installed globally, and the repository currently maintains `.specify/memory/constitution.md` and `specs/` manually without running `specify init --here`.
- **Decision**: **Keep the existing manually maintained Spec Kit structure** (`.specify/memory/constitution.md` and `specs/NNN-<slug>/`). Do **not** run `specify init --here` unless a concrete compatibility or functionality problem requires it.
- **Rationale**: Keeps the repository lean, avoids generated script/integration churn for a solo maintainer, and prevents accidental overwrites of the approved constitution or specs.
- **Options Considered**:
  - Option A: Run `specify init --here` (deferred — unnecessary overhead unless a concrete tooling gap appears).
  - **Option B (Chosen)**: Maintain minimal manual `.specify/` + `specs/` following `specify-cli` template conventions.
- **Consequences**: Zero extra generated `.specify/scripts/` or agent command files; revisit only if a documented Spec Kit compatibility or functionality need arises.

### ADR-010: Defer Web Dashboard & Do Not Activate `modern-web-guidance-plugin` Yet
- **Status**: `Accepted` (Constitution v1.0.0, Rules #7 and #9 + plugin scope)
- **Context**: `modern-web-guidance-plugin` targets HTML/CSS/client-side JS and Chrome extensions; its `SKILL.md` excludes Python/backend/CLI/SQL/CI work.
- **Decision**: Do not introduce a web UI, frontend build toolchain, or Chrome extension during Phases 0–4. Revisit `modern-web-guidance` only if a Phase 5 browser UI spec is explicitly approved.

### ADR-011: MVP Spec 001 Additions (Compare, Replay, Immutability, Doctor, Bounds)
- **Status**: `Proposed` (captured in [`specs/001-mvp-toolkit/spec.md`](../specs/001-mvp-toolkit/spec.md))
- **Context**: Pre-spec audit identified gaps beyond the initial brief: no comparison diff contract, no offline replay, no SQLite migration/immutability rule, no retention/prune CLI, no `doctor` command, no retry/response-size/escaping rules, and no `stdout`/`stderr` separation contract.
- **Decision**: Include `compare`, `replay`, `runs {list,show,export,prune}`, `doctor`, immutable `runs`/`manifests`, `PRAGMA user_version` migrations, `stderr`-only structured logging, and explicit resource/security bounds in `001-mvp-toolkit`.
- **Consequences**: Complete MVP foundation with clear measurable acceptance criteria (`SC-001`–`SC-014`) before writing Phase 1 code.

---

## 2. Open / Missing Decisions Register

| ID | Decision Needed | Blocking? | Proposed Default | Owner |
| --- | --- | --- | --- | --- |
| **OQ-01** | Migrate existing scaffold to Pydantic + HTTPX + Typer in one PR (A), incrementally (B), or keep stdlib (C)? | **Resolved** (`2026-12-25`) | Option B — incremental layer-by-layer migration, validated independently (`ADR-002`) | Maintainer |
| **OQ-02** | Keep existing `api/` frozen (A) or remove until Phase 5 (B)? | **Resolved** (`2026-12-25`) | Option A — freeze `api/app.py`, defer API work until Phase 5, keep `api/service.py` facade (`ADR-005`) | Maintainer |
| **OQ-03** | Run full `specify init --here` (A) or keep minimal manual `.specify/` + `specs/` (B)? | **Resolved** (`2026-12-25`) | Option B — keep manual Spec Kit structure; do not run `specify init --here` unless needed (`ADR-009`) | Maintainer |
| **OQ-04** | Commit `uv.lock` and switch CI to `uv sync --frozen`? Keep Python `3.11–3.14` matrix? | **Resolved** (`2026-12-25`) | Implemented & CI-verified (`b6d72a2`, `5576cd6`): `uv.lock` + pinned `astral-sh/setup-uv` (`v10.4.2`) + `uv sync --frozen` + `3.11–3.14` matrix (`ADR-003`) | Maintainer |
| **OQ-05** | SQLite schema migration approach, retention policy, and whether `AgentRun` rows are strictly immutable | No (needed for Phase 1) | `PRAGMA user_version` forward-only migrations; immutable runs (no overwrite); manual `prune` CLI | Maintainer |
| **OQ-06** | Canonical dataset format (`JSON`, `JSONL`, or `YAML`?) and default repeat count for stochastic models | No (needed for Phase 3) | Support `JSON` array + `JSONL` streaming (no PyYAML dep yet); default `repeats=1`, configurable | Maintainer |
| **OQ-07** | Token cost tracking: token counts only, or optional user-supplied pricing map? | No (needed for Phase 3) | Token counts in core + optional user-supplied pricing JSON (no hard-coded vendor prices that go stale) | Maintainer |
| **OQ-08** | HTTP security defaults: max response size, redirect policy, retry count/backoff, private-IP blocking for non-Ollama URLs | **Partially Resolved** (`T004` and `T006`/`A-08` implemented locally, uncommitted; `T012` transport/SSRF items open) | **Resolved & implemented (`T004`/`T006`)**: block `169.254.0.0/16` (incl. IPv4-mapped IPv6) and `metadata.google.internal` (case-insensitive, trailing dot) with no override; do not globally block RFC1918 in `T004` (preserves Ollama/LAN compatibility); no DNS-rebinding claim in `core/security.py` or `core/config.py`; `ConfigurationError` vs. `PolicyError` split; CLI `--allow-insecure-http` maps to `validate_outbound_url(..., allow_insecure_http=...)`; `A-08` resolved (`max_retries = 2` default, `0..5`). **Still open (`T012`)**: binding outbound connections to the validated destination against DNS resolution changes/rebinding (or an explicitly documented fail-closed HTTPX approach), explicit evaluation of non-mapped IPv6 link-local / IPv6 cloud metadata / alternative numeric IP encodings, provider-specific/user-configurable RFC1918 destination policy, HTTP retry/backoff execution, and final lock of `10 MiB` cap / `follow_redirects=False`. | Maintainer |
| **OQ-09** | OSS metadata & repo workflow: `pyproject.toml` author/URLs, PyPI publishing timing, direct push vs. PR-only on `main` | No (needed for Phase 0 closeout) | `[project.urls]` added in `T001`; author name, PyPI timing, and PR-only policy still open | Maintainer |
| **OQ-10** | Phase 1–3 agent scope: single-turn only vs. multi-turn messages, and streaming vs. non-streaming | No (needed for Phase 1–2) | Keep single-turn `PromptAgent` first + message-list core contract; defer streaming & multi-turn loop to dedicated spec | Maintainer |

---

## 3. Documented Repo Drift (T001–T002 Resolved; Remaining Tasks)

Resolved in `T001`:
- ~~`pyproject.toml`: lacks `[project.urls]` and `pydantic`/`httpx`/`typer` in `dependencies`~~ *(Resolved in `T001` [`b6d72a2`]; placeholder author name remains open under `OQ-09`.)*

Resolved in `T002` (`3c29f14`):
- ~~`AGENTS.md`: still states "stdlib only" (conflicts with Constitution v1.0.0 & `pyproject.toml`)~~ *(Resolved in `T002`.)*
- ~~`README.md`: still describes toolkit and CLI as "dependency-free" / "zero-dependency" and lacks `uv sync` instructions~~ *(Resolved in `T002`.)*
- ~~`docs/architecture.md`: refers to nonexistent `BenchmarkResult` in `core` and old stdlib transport/CLI stack~~ *(Resolved in `T002`.)*

Remaining drift intentionally untouched until the noted target task:
- `docs/getting-started.md`: still shows `pip install -e .` / `uv pip install` instead of `uv sync --frozen` — **scheduled for `T024`**.
- `docs/providers.md:69`: overstates secret-redaction guarantees relative to current key-only redactor — **scheduled for `T024`**.
- `.pre-commit-config.yaml`: pins `ruff-pre-commit v0.8.6` and `mirrors-mypy v1.13.0` while `uv.lock` resolves `ruff 0.17.8` and `mypy 2.5.0` — **needs follow-up sync task/approval**.
- `scripts/check.ps1` / `scripts/check.sh`: call bare `ruff`/`mypy`/`pytest` instead of `uv run --no-sync ...` — **needs follow-up sync task/approval**.
- `.github/workflows/release.yml`: builds/publishes tags without running checks or using locked `uv` tooling — **needs hardening before first `v*` release**.
- `src/agentops_toolkit/benchmark/__init__.py:190`: records `agent.provider.default_model` instead of the resolved model when overridden — **scheduled for `T019`**.
- `src/agentops_toolkit/storage/sqlite.py:102`: `INSERT OR REPLACE` cascades deletes onto `evaluations` (`storage/sqlite.py:48`) — **scheduled for `T011`**.
- `src/agentops_toolkit/cli/main.py:13`: eagerly imports `agentops_toolkit.api` (not `fastapi`/`uvicorn` themselves) — **scheduled for `T022`**.
- `src/agentops_toolkit/cli/main.py:68`: `OpenAICompatibleProvider.from_env()` ignores `config.openai_base_url` — **scheduled for `T021`**.
