# Evaluation & Benchmarking

## Built-in Evaluators

All evaluators return an `EvaluationResult` with:
- `evaluator`: evaluator name
- `passed`: boolean pass/fail verdict
- `score`: normalized float score in `[0.0, 1.0]`
- `reason`: concise explanation
- `details`: structured metadata dictionary

Available evaluators in `agentops_toolkit.evaluation`:

| Evaluator | Purpose |
| --- | --- |
| `ExactMatchEvaluator` | Checks exact match against `expected` (with optional strip/case sensitivity). |
| `ContainsEvaluator` | Checks whether `expected` (or a configured list of substrings) appears in output. |
| `RegexEvaluator` | Matches output against a compiled regular expression pattern. |
| `JsonValidEvaluator` | Verifies output is valid JSON and optionally contains required top-level keys. |
| `LatencyThresholdEvaluator` | Passes when `run.latency_ms <= max_latency_ms`. |

## Running an Evaluation Suite

```python
from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.evaluation import (
    ContainsEvaluator,
    EvaluationSuite,
    LatencyThresholdEvaluator,
)
from agentops_toolkit.providers import MockProvider

agent = PromptAgent(
    name="qa",
    provider=MockProvider(default_response="Paris is the capital of France."),
)
run = AgentRunner().run(agent, "Capital of France?")

suite = EvaluationSuite(
    [
        ContainsEvaluator(case_sensitive=False),
        LatencyThresholdEvaluator(max_latency_ms=500.0),
    ]
)
report = suite.evaluate(run, expected="paris")
print(report.passed, report.average_score)
```

## Benchmarking Multiple Providers

`BenchmarkRunner` runs every `BenchmarkCase` across each supplied agent/provider, evaluates the outputs using an `EvaluationSuite`, persists runs when a `RunStore` is attached, and produces a `BenchmarkReport` that can be rendered as a table or Markdown:

```python
from agentops_toolkit.benchmark import BenchmarkCase, BenchmarkRunner, format_markdown_report
```

See `examples/model-comparison/main.py` for a runnable end-to-end example.
