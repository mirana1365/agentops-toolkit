# Requirements Quality Checklist: AgentOps Toolkit MVP (`001-mvp-toolkit`)

**Purpose**: Reviewer-owned requirements-quality gate verifying completeness, consistency, clarity, measurability, and Spec Kit compliance of `specs/001-mvp-toolkit/spec.md` before implementation begins.
**Created**: 2026-12-25
**Feature**: [specs/001-mvp-toolkit/spec.md](../spec.md)

**Review Ownership**: Mark an item `[x]` only when the maintainer/reviewer determines the requirements-quality criterion is satisfied.
**Marker Semantics**: `[x]` means the requirement itself is clear, consistent, and ready to drive planning/implementation — it does **not** mean code has been implemented.

## Scope & Constitution Alignment

- [x] CHK001 Constitution v1.0.0 invariants (rules #1–#10) are enforced across FRs, NFRs, and security requirements with zero unaddressed conflicts *(reviewed 2026-12-25)*
- [x] CHK002 MVP exclusions (no web dashboard, no distributed execution, no autonomous tools, no complex multi-agent orchestration, no mandatory cloud, no paid API tests) are enforced consistently in all sections *(reviewed 2026-12-25)*
- [x] CHK003 Contradictions `C-01`–`C-07` against existing commit `e968f8c` are documented accurately without misrepresenting existing functionality *(verified against technical audit 2026-12-25)*

## Ambiguity & Decision Resolution

- [ ] CHK004 CLI exit-code contract (`A-01` / §9.3) is confirmed or amended by maintainer
- [ ] CHK005 Cost-estimation scope (`A-02` / FR-024: token-only + optional user pricing JSON) is confirmed
- [ ] CHK006 Dataset format & per-case evaluator rules (`A-03` / §6.2) are confirmed
- [ ] CHK007 Multi-trial pass rule (`A-04`: `pass_rate`, `all_pass_rate`, `mean_score`) is confirmed
- [ ] CHK008 Default content persistence (`A-05`: verbatim vs. `--content-mode hash|omit`) is confirmed
- [ ] CHK009 Non-loopback plain `http://` and metadata-IP blocking defaults (`A-06` / SEC-004) are confirmed
- [ ] CHK010 Single-turn `PromptAgent` vs. message-list contract (`A-07` / FR-011) is confirmed
- [ ] CHK011 Default retry count (`A-08`: `max_retries=2` vs. `0` for billed APIs) is confirmed
- [ ] CHK012 Raw provider response storage default (`A-09`: excluded unless `--store-raw`) is confirmed
- [ ] CHK013 Batch error isolation vs. `--fail-fast` (`A-10` / FR-019) is confirmed
- [x] CHK014 Blocking repo decisions (`OQ-01` stack migration, `OQ-02` existing `api/`, `OQ-03` `specify init`, `OQ-04` `uv.lock`) are resolved in `docs/decisions.md` *(resolved `2026-12-25`: Option B incremental, freeze `api/app.py`, keep manual Spec Kit, `uv.lock` implemented in `T001` pending remote CI)*

## Completeness & Measurability

- [x] CHK015 Every user story (`US-1`–`US-8`) has priority, independent test description, and testable Given/When/Then scenarios *(verified 2026-12-25)*
- [ ] CHK016 Every functional requirement (`FR-001`–`FR-046`) is unambiguous, testable, and free of vendor lock-in *(left open until `A-01`, `A-02`, `A-06`, `A-08`, `A-09` `[NEEDS CLARIFICATION]` tags are confirmed)*
- [x] CHK017 Every non-functional requirement (`NFR-001`–`NFR-012`) defines an explicit measurable threshold or verification check *(verified 2026-12-25)*
- [x] CHK018 Provider abstraction covers both `OpenAICompatibleProvider` and `OllamaProvider` plus `FakeProvider`, with an identical 12-case contract test matrix *(verified 2026-12-25)*
- [x] CHK019 SQLite schema covers immutability (no cascade-deleting upsert bug), `PRAGMA user_version` migrations, `busy_timeout`, WAL, and pruning *(verified 2026-12-25)*
- [x] CHK020 Event/logging schema strictly separates `stdout` (machine-readable output) from `stderr` (structured JSON logs) *(verified 2026-12-25)*

## Security & Testability

- [x] CHK021 Secret management covers both key-based and value-based scrubbing across logs, spans, errors, config files, and URLs *(verified 2026-12-25)*
- [x] CHK022 Prompt/report injection defenses cover Markdown pipe/newline escaping and CSV formula neutralization *(verified 2026-12-25)*
- [x] CHK023 External tool execution is explicitly fail-closed (no executor; `tool_calls` ignored or rejected) *(verified 2026-12-25)*
- [x] CHK024 Traceability matrix maps every User Story to FRs, SCs, and verification layers, with all default tests offline and deterministic *(verified 2026-12-25)*
