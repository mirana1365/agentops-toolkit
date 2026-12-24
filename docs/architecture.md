# Architecture

`agentops-toolkit` separates orchestration, model providers, evaluation, benchmarking, observability, persistence, and transport layers behind small typed interfaces.

## Module Overview

```text
CLI / FastAPI / Python SDK
          │
          ▼
    AgentOpsService  (optional facade for API & tooling)
          │
    ┌─────┴───────────────┬──────────────────┐
    ▼                     ▼                  ▼
AgentRunner         EvaluationSuite    BenchmarkRunner
    │                     │                  │
    ├──► BaseAgent        └──► Evaluator     ├──► AgentRunner
    ├──► ModelProvider                       └──► EvaluationSuite
    ├──► Tracer / MetricsCollector / Logger
    └──► RunStore (InMemoryStore / SQLiteStore)
```

## Layers

1. **`core`**: immutable dataclasses (`Message`, `ProviderRequest`, `ProviderResponse`, `TokenUsage`, `AgentRun`, `EvaluationResult`, `BenchmarkResult`), runtime config (`ToolkitConfig`), errors (`ToolkitError` hierarchy), and structural protocols (`ModelProvider`, `RunStore`, `Evaluator`).
2. **`providers`**: concrete model adapters built over a minimal stdlib HTTP helper (`http.py`) with URL-scheme validation and explicit timeouts. `MockProvider` supports deterministic tests and offline demos; `OpenAICompatibleProvider` targets `/v1/chat/completions`; `OllamaProvider` targets `/api/chat`.
3. **`agents`**: `PromptAgent` turns user prompts plus optional system instructions into provider requests. `AgentRunner` wraps execution in tracing spans, records latency and token metrics, captures errors cleanly, and persists the resulting `AgentRun`.
4. **`evaluation`**: composable deterministic evaluators (`ExactMatchEvaluator`, `ContainsEvaluator`, `RegexEvaluator`, `JsonValidEvaluator`, `LatencyThresholdEvaluator`) executed together via `EvaluationSuite`.
5. **`benchmark`**: runs a shared list of `BenchmarkCase` items across multiple providers/agents, aggregates pass rates and latency statistics (mean, p95), and formats text or Markdown comparison reports.
6. **`observability`**: lightweight in-memory `Tracer` with context-managed `Span`s, thread-safe `MetricsCollector`, and JSON-line `StructuredLogger` helper.
7. **`storage`**: `InMemoryStore` for fast tests and `SQLiteStore` using parameterized SQLite statements with WAL mode enabled for local durability.
8. **`cli` and `api`**: `argparse` CLI (`agentops`) with zero external dependencies, and `AgentOpsService` paired with an optional FastAPI app factory (`create_app()`).

## Design Principles

- **Zero mandatory runtime dependencies** in the core package.
- **Explicit error handling**: errors from providers, config, HTTP transport, and storage raise typed `ToolkitError` subclasses.
- **Secret hygiene**: API keys are held only in provider memory for outbound `Authorization` headers and are excluded from logs and run payloads.
- **Offline testability**: unit and integration tests run deterministically with `MockProvider` and injected HTTP transports.
