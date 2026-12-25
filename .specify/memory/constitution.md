# AgentOps Toolkit Constitution

- **Status**: Approved v1.0.0
- **Ratified Date**: 2026-12-25
- **Last Amended**: 2026-12-25
- **Workflow**: Spec Kit specification-first development (no feature implementation before an approved spec)
- **Target Maintainer Profile**: Solo maintainer, open-source contributors, low operational overhead

## 1. Mission & Identity

AgentOps Toolkit is a **local-first, open-source, vendor-neutral Python toolkit** for developing, running, evaluating, comparing, and monitoring AI agents on modest hardware.

## 2. Core Principles

1. **Local-First & Modest Hardware**: Every core workflow (run, evaluate, compare, persist, inspect) MUST operate locally without mandatory cloud services, containers, GPUs, or external databases.
2. **Vendor Neutrality**: Core domain logic, agent orchestration, evaluation, benchmarking, and storage MUST NOT import or assume any specific LLM vendor SDK.
3. **Open-Source First & Solo-Maintainer Simplicity**: Prefer minimal, well-maintained, mainstream libraries (`pydantic`, `httpx`, `typer`, stdlib `sqlite3`) over sprawling frameworks, abstractions, or microservices. Every dependency added MUST justify its maintenance and footprint cost.
4. **Reproducibility by Default**: Evaluations and benchmarks MUST record enough metadata (dataset hash, evaluator names/configs/versions, provider/model identifier, generation parameters, toolkit version, timestamp, and optional seed) to explain and reproduce results—while honestly documenting inherent LLM non-determinism.
5. **Independent Testability**: Agents, evaluators, storage backends, and HTTP adapters MUST be testable offline using deterministic fake providers and injected/mocked HTTP transports.
6. **Security by Design**: Secrets never touch logs, traces, error payloads, SQLite rows, or Git. Network calls enforce explicit URL validation, timeouts, and safe error messages. External tool execution is **disabled by default** until explicit safety controls are approved and tested.
7. **CLI & Library First**: The Python SDK and CLI are primary interfaces. Optional HTTP APIs (FastAPI) remain decoupled extras; web UIs/dashboards are deferred until CLI/library workflows are mature and justified.
8. **Specification-First Discipline**: No production code or schema change ships without a reviewed spec, explicit acceptance criteria, automated tests, and matching documentation.

## 3. Binding Architectural Rules

1. **No Vendor Lock-in in Core**: `core`, `agents`, `evaluation`, `benchmark`, `observability`, and `storage` MUST NOT depend on any vendor-specific SDK or HTTP wire format.
2. **Common Provider Contract**: All providers (starting with OpenAI-compatible APIs and Ollama, plus deterministic test/mock providers) MUST implement a single typed provider protocol returning normalized responses, usage, and errors.
3. **Independent Agent Testing**: Agents MUST accept an injected provider protocol so unit tests never require network access, API keys, or a running Ollama daemon.
4. **Reproducible Evaluations**: Every evaluation/benchmark run MUST be linked to a deterministic manifest capturing dataset digest, evaluator configuration, model/provider parameters, and software version.
5. **Zero Secret Leakage**: API keys, bearer tokens, and `Authorization` headers MUST NEVER be logged, serialized into run metadata/errors, returned in API responses, or committed to Git. Redaction MUST apply to both structured keys and known secret patterns in string values where feasible.
6. **Gated External Tool Execution**: Tool/function execution (shell, filesystem, network, subprocess, code exec) MUST NOT be enabled unless gated by explicit opt-in, allowlists, input validation, timeouts, sandboxing boundaries, and audit logging defined in an approved spec.
7. **No Unnecessary Frameworks or Microservices**: Avoid LangChain/heavy orchestration frameworks, message brokers, background workers, vector databases, ORMs, or multi-service topologies unless proven necessary by a ratified ADR.
8. **Modest Hardware Compatibility**: Keep baseline memory footprint low, avoid mandatory ML/GPU dependencies in core, enforce streaming/bounds or size limits on HTTP responses where appropriate, and keep CLI startup fast.
9. **No Premature Dashboard**: Do NOT add frontend frameworks, build toolchains (Node/Vite/React), or web dashboards during core phases. Text, Markdown, JSON, and SQLite exports cover initial inspection needs.
10. **Tests & Docs With Every Feature**: Every feature PR MUST include unit/integration tests covering happy path and failure modes, plus updated docs (`docs/`, CLI help, or spec status).

## 4. Technical Stack Policy

| Concern | Target Standard | Policy |
| --- | --- | --- |
| Language | Python 3.11+ | Supported matrix verified in CI |
| Packaging & deps | `uv` + `pyproject.toml` + `uv.lock` | Lockfile committed for reproducible installs |
| Data validation | Pydantic v2 | Used for domain schemas, configs, datasets, manifests |
| HTTP client | HTTPX | Explicit timeouts, URL checks, injected `MockTransport` in tests |
| CLI | Typer | Thin wrapper over service/core layer; machine-readable `--json` output |
| Persistence | SQLite (`sqlite3`, stdlib) | Parameterized SQL only, WAL mode, `busy_timeout`, explicit schema migrations |
| Testing | Pytest | Deterministic, offline by default; network/Ollama tests opt-in marked |
| Lint & format | Ruff | Zero errors, formatted check enforced in CI |
| Type checking | Mypy (`strict`) | Strict typing across `src/agentops_toolkit` |
| Optional API | FastAPI + Uvicorn (`[api]` extra) | Deferred for new feature work until core foundation is stable |

> **Migration & API Freeze Status**: On `2026-12-25`, the maintainer accepted incremental layer-by-layer migration (`ADR-002` / `OQ-01`, Option B — each architectural layer implemented and validated independently), freezing `src/agentops_toolkit/api/app.py` until Phase 5 (`ADR-005` / `OQ-02`, Option A — keeping `api/service.py` as the framework-agnostic facade), and retaining the manually maintained Spec Kit structure (`ADR-009` / `OQ-03`, Option B). Core dependencies and `uv.lock` (`ADR-003` / `OQ-04`) were implemented in `T001` (`b6d72a2`), with `astral-sh/setup-uv` pinned to `v10.4.2` (`36300bab3f61b84e19f32b6bd26b7897f3c7e951`) in `5576cd6`, pushed, and verified by remote CI on Python `3.11–3.14`. Repository guidance and architecture documentation (`AGENTS.md`, `README.md`, `docs/architecture.md`) were synchronized in `T002` (`3c29f14`, pushed, remote CI passed on Python `3.11–3.14`). Phase 1 `T003` (typed error hierarchy in `core/errors.py`), `T004` (centralized security utilities in `core/security.py`), and `T005` (strict frozen Pydantic v2 models in `core/models.py`, including adversarial audit and audit-fix pass) are implemented and locally validated (uncommitted; full suite `229 passed`; no remote CI run claimed for `T003`–`T005`). Caller integration for `T004` remains pending in `T008`, `T012`, `T016`, and `T019`; `T005` deferred migration items remain tracked in `T011`, `T013`–`T016`, `T017`, and `T019`. Remaining `src/` modules on `main` (`e968f8c`) still use legacy `urllib.request`, `argparse`, and SQLite/benchmark dataclasses until migrated incrementally in `T006`–`T022`. See [`docs/decisions.md`](../../docs/decisions.md).

## 5. Non-Goals (Out of Scope for Initial Releases)

- Hosted SaaS platform, multi-tenant auth, RBAC, or billing
- Real-time web dashboard / React SPA / Chrome extension
- Distributed job queues, Kubernetes manifests, or microservices
- Mandatory vector databases, RAG pipelines, or document ingestion stacks
- Built-in unrestricted autonomous tool execution (shell/browser/filesystem agents)
- Replacing general-purpose agent orchestration frameworks (e.g., graph engines)
- Vendor-exclusive features that break the normalized provider contract
- Hosting, training, or quantizing model weights

## 6. Development & Quality Gates

Before any feature milestone is accepted:

1. Spec exists under `specs/<id>-<slug>/` with explicit goals, non-goals, contracts, edge cases, and acceptance criteria.
2. Architectural impact is captured in `docs/decisions.md` if it introduces dependencies, schema changes, public API changes, or security boundaries.
3. Static checks pass: `ruff check .`, `ruff format --check .`, `mypy`.
4. Tests pass: `pytest` (offline, deterministic).
5. Security review checklist completed for any PR touching HTTP transport, storage, logging, config, API, or tools.
6. Documentation updated alongside public behavior.

## 7. Governance & Amendments

- Decisions are recorded as numbered ADRs in `docs/decisions.md` with status (`Proposed`, `Accepted`, `Superseded`, `Deferred`).
- Amending this Constitution requires a documented rationale, explicit maintainer approval, version bump (semantic: major for principle removals/redefinitions, minor for additions/expansions, patch for clarifications), and sync of `AGENTS.md` once approved.
- If code and this Constitution diverge, the divergence MUST be documented explicitly in `docs/decisions.md` rather than hidden.
