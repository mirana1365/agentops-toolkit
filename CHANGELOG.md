# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-25

### Added
- Initial repository scaffold and MIT license.
- Core domain models, configuration, error hierarchy, and typing protocols (`core`).
- Agent base class, `PromptAgent`, and `AgentRunner` with tracing, metrics, and persistence (`agents`).
- Provider abstraction, registry, mock provider, OpenAI-compatible HTTP provider, and Ollama local provider (`providers`).
- Deterministic evaluators (exact match, substring, regex, JSON validity, latency threshold) and `EvaluationSuite` (`evaluation`).
- Benchmark case loader, multi-provider runner, and summary/Markdown reporting (`benchmark`).
- In-memory tracing spans, structured JSON logger, and metric collector (`observability`).
- In-memory and SQLite storage backends with parameterized queries (`storage`).
- Command-line interface (`agentops`) and optional FastAPI service layer (`cli`, `api`).
- Unit tests, integration tests, runnable examples, CI/release workflows, and documentation.
