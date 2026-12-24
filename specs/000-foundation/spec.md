# Spec 000: AgentOps Toolkit Foundation & Architectural Baseline

- **Status**: Historical Phase 0 Snapshot *(pre-`T001`; subsequent decisions recorded in [`docs/decisions.md`](../../docs/decisions.md))*
- **Spec Kit Phase**: Foundation (Pre-Implementation Snapshot)
- **Implementation Status**: **No application code changes authorized by this historical snapshot.**

> **Historical Snapshot Note**: This document preserves the Phase 0 pre-implementation audit and risk register captured before `T001` and before maintainer decisions `OQ-01`–`OQ-04` were finalized. For current accepted decisions (`ADR-002` Option B, `ADR-005` Option A, `ADR-009` Option B, and `ADR-003` implemented locally in `T001` with remote CI pending), see [`docs/decisions.md`](../../docs/decisions.md).

---

## 1. Concise Project Overview

**AgentOps Toolkit** is a lightweight, local-first, open-source Python (3.11+) toolkit enabling independent AI developers, researchers, students, and contributors to:

1. **Develop & run** testable, provider-independent AI agents against OpenAI-compatible HTTP APIs and local Ollama models.
2. **Evaluate** agent outputs with composable, reproducible evaluators and versioned datasets.
3. **Compare (benchmark)** agents, prompts, and models side-by-side with explicit manifests and human/machine-readable reports (text, Markdown, JSON).
4. **Monitor & persist** execution traces, latency, token usage, and evaluation outcomes locally in SQLite without standing up cloud infrastructure or dashboards.

The architecture centers on a thin, vendor-neutral Python core wrapped by a Typer CLI, with FastAPI preserved/deferred as an optional later interface.

---

## 2. Workspace & Tooling Inspection Summary

Inspected on `2026-12-25` at the repository root (read-only audit; no source, test, or config files modified):

### 2.1 Repository & CI State
- **Git**: Branch `main` tracking `origin/main` (`https://github.com/mirana1365/agentops-toolkit.git`), single commit `e968f8c` (`chore: initial scaffold for agentops-toolkit`, 69 tracked files).
- **CI (remote, pre-existing scaffold)**: GitHub Actions run `51676958148` completed with `conclusion: "success"` across Python `3.11`, `3.12`, `3.13`, and `3.14` (Ruff check, Ruff format check, mypy, pytest).
- **Local tests**: Not re-run during this foundation task because no code was modified. (Prior turn executed pytest on `e968f8c`: 22 passed; not a claim about any future target stack.)
- **Existing layout**: `.github/`, `docs/`, `examples/`, `scripts/`, `src/agentops_toolkit/` (`core`, `agents`, `providers`, `evaluation`, `benchmark`, `observability`, `storage`, `cli`, `api`), `tests/` (`unit`, `integration`, `fixtures`), root docs/configs, and `.venv/` (CPython 3.14.7 with editable install + `[api,dev]` packages).
- **Missing lockfile**: No `uv.lock` exists.

### 2.2 Spec Kit Tooling
- **`specify-cli`**: Installed globally via `uv tool` in the user-local executable directory (`specify.exe`), version **`1.1.0`** (running under Python `3.12.13`).
- **`specify check`**: Detects Antigravity, VS Code, Claude Code, Codex CLI, and other tools as available.
- **Project initialization**: **Not initialized** in this repository (no `.specify/` or `specs/` existed prior to this foundation draft; `specify integration list` returned `Error: Not a Spec Kit project (no .specify/ directory)`). Full `specify init --here` was intentionally **deferred** until approval so no unrequested integration/template files are added.

### 2.3 Plugin Check (`modern-web-guidance-plugin`)
- Inspected in the user plugin configuration directory (`modern-web-guidance-plugin`).
- Contains `modern-web-guidance` (HTML/CSS/client-side JS guidance) and `chrome-extensions` skills.
- Its own `SKILL.md` excludes backend/Python/CLI/SQL/CI/infra tasks. **Not applicable** to the current foundation or core CLI phases (and Rule #9 excludes premature dashboards). Retained as an optional reference only if a browser UI is ever approved in a future phase.

### 2.4 Current Codebase vs. Target Direction (Gap Audit)

| Area | Existing `v0.1.0` Scaffold (`e968f8c`) | Target Direction | Gap / Observation |
| --- | --- | --- | --- |
| Dependency mgmt | `pyproject.toml` (`dependencies = []`), no `uv.lock` | `uv` + lockfile | Need `uv.lock` and CI `uv sync --frozen` decision |
| Data validation | Frozen `@dataclass` in `core/models.py` | **Pydantic** | Full migration or selective boundary validation not decided |
| HTTP client | `urllib.request` in `providers/http.py` | **HTTPX** | Missing SSRF/redirect policy, size limit, retry policy, async option |
| CLI | `argparse` in `cli/main.py` | **Typer** | `cli/main.py` also eagerly imports `agentops_toolkit.api` |
| Persistence | `SQLiteStore` with raw DDL (`CREATE TABLE IF NOT EXISTS`) | SQLite w/ reliability | No schema versioning/migrations, no `busy_timeout`, `INSERT OR REPLACE` cascades deletes onto `evaluations` |
| FastAPI interface | Already implemented in `api/app.py` (`[api]` extra) | Later optional interface | Needs freeze/keep/defer decision |
| Providers | `MockProvider`, `OpenAICompatibleProvider`, `OllamaProvider` | OpenAI-compatible + Ollama | `OpenAICompatibleProvider.from_env()` ignores `ToolkitConfig.openai_base_url`; no streaming/retry/normalized error codes |
| Evaluation | 5 deterministic evaluators + `EvaluationSuite` | Reproducible evals | Missing dataset hashing, evaluator version/config snapshot, non-deterministic repeat/variance support |
| Benchmark | `BenchmarkRunner`, text/Markdown/JSON output | Reproducible comparisons | Missing run manifest; `AgentBenchmarkSummary.model` uses `default_model` instead of actual overridden model (`benchmark/__init__.py:190`) |
| Observability | `Tracer`, `MetricsCollector`, `StructuredLogger` | Secret-safe monitoring | `logging.py` redacts keys only (not secrets embedded in strings/errors); `AgentRunner._execute()` persists raw `str(exc)` |
| Tool execution | `Role` literal includes `"tool"`; no executor exists | Disabled unless safety-gated | No `ToolPolicy` spec yet |
| Docs drift | `AGENTS.md` mandates "stdlib only"; `README.md` says "dependency-free"; `docs/architecture.md` names nonexistent `BenchmarkResult` | Consistent spec-first docs | Do not update until migration ADR is approved |
| Package metadata | Placeholder author; no `[project.urls]` | Public OSS repo metadata | Repo exists at `mirana1365/agentops-toolkit` |

---

## 3. Architectural Risks Register

| ID | Risk | Likelihood | Impact | Current Exposure | Planned Mitigation |
| --- | --- | --- | --- | --- | --- |
| R-01 | **Rework / double-architecture drift** between existing stdlib scaffold (`e968f8c`) and target Pydantic/HTTPX/Typer stack | High | High | High (active conflict in `AGENTS.md` & `src/`) | Resolve ADR-002 before writing feature code; migrate cleanly once or explicitly stage module-by-module |
| R-02 | **Secret leakage via string values & exceptions** (`AgentRun.error`, prompts, HTTP errors, `ProviderResponse.raw`) | Medium | Critical | Medium (`logging.py` only redacts dict keys) | Add value-level secret scrubbing (`Bearer ...`, `sk-...`, configured key values) and sanitize exception messages before logging/persisting |
| R-03 | **Silent data loss on SQLite upsert** (`INSERT OR REPLACE` triggers `ON DELETE CASCADE` on `evaluations` in `storage/sqlite.py:102,48`) | Medium | High | Present today if `run_id` is reused | Replace with `INSERT ... ON CONFLICT(run_id) DO UPDATE` or forbid overwriting immutable runs |
| R-04 | **SSRF / unsafe outbound HTTP** when user-supplied `base_url` points to metadata endpoints (`169.254.169.254`), unexpected schemes, redirects, or huge responses | Medium | High | Medium (`http.py` checks only scheme/netloc/timeout) | Disable or validate redirects on HTTPX, enforce max response bytes, document localhost allowance for Ollama vs. remote hosts, optionally block link-local metadata IPs |
| R-05 | **Non-reproducible evaluation & benchmark results** due to missing manifests, unpinned parameters, and LLM stochasticity | High | High | High (no manifest/hash today) | Store `RunManifest` (dataset SHA-256, evaluator configs/versions, model/provider/temp/seed, toolkit & Python version, git SHA); support repeated trials with variance reporting |
| R-06 | **SQLite schema lock-in & concurrency errors** (no migrations, no `busy_timeout`, per-call open/close) | High | Medium | Present today | Use `PRAGMA user_version` + forward-only numbered migrations, `busy_timeout`, clear connection lifecycle, and backup-before-migrate rule |
| R-07 | **Scope creep / solo-maintainer burnout** (premature FastAPI features, dashboards, LLM-as-judge, multi-agent orchestration, heavy deps) | High | High | Medium (FastAPI already scaffolded early) | Enforce Constitution non-goals, freeze `[api]` expansion until CLI/eval core is solid, require spec + ADR for every new dependency |
| R-08 | **Provider dialect divergence** across OpenAI-compatible gateways (missing `usage`, differing error shapes, auth headers, `max_tokens` vs `max_completion_tokens`) and Ollama API changes | High | Medium | Medium | Contract tests with recorded JSON fixtures per provider dialect; typed normalized error taxonomy (auth, rate-limit, timeout, bad response) |
| R-09 | **Premature/unsafe tool execution** if `"tool"` role leads to ad-hoc shell/filesystem/code execution | Medium | Critical | Low today (no executor exists) | Hard rule: tool execution stays disabled until dedicated safety spec (allowlist, explicit opt-in, timeout, sandbox, audit log) is ratified |
| R-10 | **Modest-hardware / startup bloat** from adding Pydantic/HTTPX/Typer eagerly or buffering unbounded outputs in RAM | Medium | Medium | Low today | Lazy-import optional extras (`api`), keep core deps strictly `{pydantic, httpx, typer}`, stream or truncate oversized outputs/logs, test import time & memory |
| R-11 | **Prompt injection / untrusted dataset payloads** when running eval datasets from third parties or rendering Markdown reports | Medium | Medium | Low-Medium | Escape Markdown table pipes/newlines in report formatters; never evaluate dataset strings as Python/regex unsafely (guard regex timeouts/complexity if user-supplied) |
| R-12 | **Spec Kit bootstrap conflict** if `specify init --here --force` later overwrites `.specify/memory/constitution.md` | Medium | Low | Low | Reconcile or preserve `.specify/memory/constitution.md` explicitly when running `specify init` |

---

## 4. Principles & Non-Goals

Authoritative definitions live in [`.specify/memory/constitution.md`](../../.specify/memory/constitution.md). Summary:

- **Principles**: Local-first, modest hardware, vendor neutrality, open-source solo-maintainer simplicity, reproducible evaluations, independent offline testability, security by design, CLI/library first, specification-first discipline.
- **Non-Goals (Initial Releases)**: Hosted SaaS/auth/multi-tenancy, web dashboards/SPAs/extensions, microservices/queues/Kubernetes, vector DBs/RAG stacks, unrestricted autonomous tool execution, heavyweight orchestration frameworks, vendor-exclusive APIs, model training/hosting.

---

## 5. Missing Decisions (Summary)

Full options, trade-offs, and proposed defaults are tracked in [`docs/decisions.md`](../../docs/decisions.md). Blocking decisions requiring approval before implementation starts:

1. **OQ-01 (Blocking)**: Migrate existing stdlib scaffold to Pydantic + HTTPX + Typer now (in a single refactor PR) vs. stage incrementally vs. keep core stdlib-only?
2. **OQ-02 (Blocking)**: Freeze/keep existing optional `api/` (FastAPI) as-is during core phases, or remove it until the later optional API phase?
3. **OQ-03 (Blocking)**: Initialize full Spec Kit scaffolding (`specify init --here --integration antigravity` + `sh`/`ps`/`py` scripts) now or keep lightweight `.specify/memory/` + `specs/` files only?
4. **OQ-04 (Blocking)**: Adopt `uv.lock` + `uv sync --frozen` in CI, and define minimum Python support window (keep `3.11–3.14` matrix?).
5. **OQ-05**: Storage schema & migration strategy (`PRAGMA user_version` forward-only SQL migrations + fixing `INSERT OR REPLACE` cascade bug + retention/export policy).
6. **OQ-06**: Reproducibility manifest schema & dataset format (`JSON` vs `JSONL` vs `YAML`, mandatory vs. optional fields, repeat count & scoring rules for stochastic models).
7. **OQ-07**: Cost estimation policy (opt-in static pricing table vs. token-only tracking with no built-in prices).
8. **OQ-08**: HTTP security & provider error/retry policy (redirects, max response size, localhost vs. private-IP SSRF rule, exponential backoff defaults, secret scrubbing patterns).
9. **OQ-09**: Public OSS metadata & release policy (`pyproject.toml` author/URLs, changelog automation, PyPI publishing timing, branch protection / PR workflow on `main`).
10. **OQ-10**: Agent scope & tool-execution boundary for Phase 1–3 (single-turn vs. multi-turn conversation history, streaming support, keeping tool execution explicitly deferred).

---

## 6. Phased Development Plan (Proposal — Pending Approval)

Each phase requires an approved Spec Kit feature spec (`specs/00X-<name>/spec.md`), plan, tasks, tests, docs, and green CI before moving on.

| Phase | Name | Scope & Deliverables | Exit Criteria / Verification Gate |
| --- | --- | --- | --- |
| **Phase 0** | **Foundation & Spec Governance** *(Current — Draft)* | Constitution, Spec 000, ADR/OQ log; resolve OQ-01..OQ-04; initialize Spec Kit (if approved); reconcile `AGENTS.md`, `README.md`, `docs/architecture.md`; update repo metadata & commit `uv.lock`. | Maintainer approves Constitution + blocking ADRs; CI green; zero doc/rule contradiction. |
| **Phase 1** | **Core Contracts & Stack Alignment** | Migrate (per ADR-002) core models/config/manifest to Pydantic v2, HTTP layer to HTTPX (with timeout, URL, redirect, size limits, error taxonomy), CLI shell to Typer; add value-level secret redaction; fix `AgentBenchmarkSummary.model` and `SQLiteStore` `INSERT OR REPLACE` cascade bug; add `PRAGMA user_version` migrations & `busy_timeout`. | 100% offline tests with `httpx.MockTransport` & fake provider; `mypy --strict`, `ruff`, `pytest` green; CLI `--json` contract documented. |
| **Phase 2** | **Provider Hardening (OpenAI-Compat & Ollama)** | Normalize responses, token usage, error classes, and optional retry/backoff; fixture-based contract tests covering gateway dialects (missing usage, 401/429/5xx, malformed JSON, timeouts); fix `OpenAICompatibleProvider.from_env()` vs `ToolkitConfig`; optional opt-in live smoke test marker (`@pytest.mark.live`). | Contract tests pass offline; documented provider setup & troubleshooting; zero secret leakage verified in error/log tests. |
| **Phase 3** | **Reproducible Evaluation & Benchmark Comparison** | Dataset loader & validator (schema + SHA-256 hash), evaluator versioning/config metadata, `RunManifest` persistence, multi-trial repeat runs with pass-rate/score/latency variance, baseline-vs-candidate diff command (`agentops compare`), Markdown escaping & JSON/CSV export. | Re-running with mock provider yields byte-identical manifests/hashes; diff & variance unit tests pass; example workflows verified. |
| **Phase 4** | **Local Monitoring & Maintenance Ergonomics** | Structured trace/span export (JSONL / local SQLite trace query), retention/pruning CLI (`agentops runs prune`), summary stats (`agentops stats`), optional SQLite-to-JSONL export, basic doctor command (`agentops doctor`) checking config/Ollama reachability safely. | Runs smoothly on modest hardware; pruning/export tests pass; no daemon or external collector required. |
| **Phase 5** | **Optional Interfaces & Deferred Extensions** | Review demand before building: (a) formalize/unfreeze FastAPI `[api]` extra with auth/CORS/rate-limit spec; (b) LLM-as-judge evaluator (explicitly marked non-deterministic & cost-aware); (c) safe tool-execution framework **only** after dedicated security spec; (d) optional web UI (only if explicitly approved — `modern-web-guidance` relevant here). | Separate ratified ADR + security review per extension before implementation. |

---

## 7. Foundation Review / Approval Checklist

Before moving out of Phase 0 into implementation, maintainer approval is requested on:

- [ ] Project overview and target users match intent
- [ ] Constitution (`.specify/memory/constitution.md`) rules and non-goals approved
- [ ] Risk register covers top concerns (any missing risks?)
- [ ] Blocking decisions **OQ-01 through OQ-04** resolved in `docs/decisions.md`
- [ ] Phased plan (Phase 0 → Phase 5) sequence approved
- [ ] Permission granted to update `AGENTS.md`, `README.md`, `docs/architecture.md`, and run `specify init` (if chosen) as the first Phase 0 closeout step
