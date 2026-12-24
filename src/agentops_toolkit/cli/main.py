"""argparse-based CLI entrypoint for agentops-toolkit."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from agentops_toolkit.agents import AgentRunner, PromptAgent
from agentops_toolkit.api import AgentOpsService, create_app
from agentops_toolkit.benchmark import (
    BenchmarkRunner,
    format_markdown_report,
    format_text_report,
    load_benchmark_cases,
)
from agentops_toolkit.core.config import ToolkitConfig
from agentops_toolkit.core.errors import ToolkitError, ValidationError
from agentops_toolkit.evaluation import ContainsEvaluator, EvaluationSuite
from agentops_toolkit.providers import (
    MockProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    ProviderRegistry,
)
from agentops_toolkit.storage import SQLiteStore


def build_default_registry(config: ToolkitConfig) -> ProviderRegistry:
    """Create a ProviderRegistry populated with the built-in providers."""
    registry = ProviderRegistry()
    registry.register(
        MockProvider(
            name="mock",
            model="mock-v1",
            responses={
                "What is the capital of France?": "Paris is the capital of France.",
                "Return JSON ok": '{"status": "ok"}',
            },
            default_response="Mock response: agentops-toolkit is ready.",
            latency_ms=5.0,
        )
    )
    registry.register(
        MockProvider(
            name="mock-fast",
            model="mock-fast-v1",
            responses={
                "What is the capital of France?": "Paris",
                "Return JSON ok": '{"status": "ok"}',
            },
            default_response="ok",
            latency_ms=1.5,
        )
    )
    registry.register(
        OllamaProvider(
            name="ollama",
            model="llama3.2",
            base_url=config.ollama_base_url,
            timeout_seconds=config.request_timeout_seconds,
        )
    )
    registry.register(
        OpenAICompatibleProvider.from_env(
            name="openai",
            model="gpt-4o-mini",
            timeout_seconds=config.request_timeout_seconds,
        )
    )
    return registry


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="agentops",
        description="Run, evaluate, benchmark, and inspect AI agent workflows.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Execute a single agent prompt.")
    run_parser.add_argument("--prompt", required=True, help="User prompt text.")
    run_parser.add_argument("--provider", default="mock", help="Registered provider name.")
    run_parser.add_argument("--agent", default="cli-agent", help="Agent name recorded in storage.")
    run_parser.add_argument("--system", default=None, help="Optional system prompt.")
    run_parser.add_argument("--model", default=None, help="Optional model override.")
    run_parser.add_argument("--db", default="agentops.db", help="Path to SQLite database.")
    run_parser.add_argument("--json", action="store_true", help="Emit JSON output.")

    eval_parser = subparsers.add_parser("eval", help="Evaluate an agent on a JSON dataset.")
    eval_parser.add_argument("--dataset", required=True, help="Path to JSON evaluation cases.")
    eval_parser.add_argument("--provider", default="mock", help="Registered provider name.")
    eval_parser.add_argument("--agent", default="eval-agent", help="Agent name.")
    eval_parser.add_argument("--db", default="agentops.db", help="Path to SQLite database.")

    bench_parser = subparsers.add_parser("benchmark", help="Benchmark multiple providers.")
    bench_parser.add_argument("--cases", required=True, help="Path to JSON benchmark cases.")
    bench_parser.add_argument(
        "--providers",
        default="mock,mock-fast",
        help="Comma-separated list of registered provider names.",
    )
    bench_parser.add_argument(
        "--format",
        choices=("text", "markdown", "json"),
        default="text",
        help="Report output format.",
    )
    bench_parser.add_argument("--db", default="agentops.db", help="Path to SQLite database.")

    runs_parser = subparsers.add_parser("runs", help="List persisted agent runs.")
    runs_parser.add_argument("--db", default="agentops.db", help="Path to SQLite database.")
    runs_parser.add_argument("--limit", type=int, default=20, help="Maximum number of runs.")
    runs_parser.add_argument("--agent", default=None, help="Filter by agent name.")
    runs_parser.add_argument("--json", action="store_true", help="Emit JSON output.")

    serve_parser = subparsers.add_parser("serve", help="Run the optional FastAPI server.")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Bind host.")
    serve_parser.add_argument("--port", type=int, default=8000, help="Bind port.")
    serve_parser.add_argument("--db", default="agentops.db", help="Path to SQLite database.")

    return parser


def _cmd_run(args: argparse.Namespace, config: ToolkitConfig, stdout: TextIO) -> int:
    registry = build_default_registry(config)
    store = SQLiteStore(args.db)
    runner = AgentRunner(store=store)
    provider = registry.get(args.provider)
    agent = PromptAgent(
        name=args.agent,
        provider=provider,
        system_prompt=args.system,
        model=args.model,
    )
    record = runner.run(agent, args.prompt)
    if args.json:
        stdout.write(json.dumps(record.to_dict(), indent=2) + "\n")
    else:
        stdout.write(f"Run ID:   {record.run_id}\n")
        stdout.write(f"Status:   {record.status}\n")
        stdout.write(f"Provider: {record.provider_name} ({record.model})\n")
        stdout.write(f"Latency:  {record.latency_ms:.2f} ms\n")
        stdout.write(f"Output:   {record.output}\n")
    return 0 if record.status == "ok" else 1


def _cmd_eval(args: argparse.Namespace, config: ToolkitConfig, stdout: TextIO) -> int:
    cases = load_benchmark_cases(Path(args.dataset))
    registry = build_default_registry(config)
    store = SQLiteStore(args.db)
    runner = AgentRunner(store=store)
    provider = registry.get(args.provider)
    agent = PromptAgent(name=args.agent, provider=provider)
    suite = EvaluationSuite([ContainsEvaluator(case_sensitive=False)])

    passed_count = 0
    results_payload = []
    for case in cases:
        record = runner.run(agent, case.prompt, metadata={"case_id": case.case_id})
        report = suite.evaluate(record, expected=case.expected)
        store.save_evaluation(report)
        if report.passed:
            passed_count += 1
        results_payload.append({"case_id": case.case_id, **report.to_dict()})

    summary = {
        "provider": provider.name,
        "total": len(cases),
        "passed": passed_count,
        "pass_rate": (passed_count / len(cases)) if cases else 0.0,
        "results": results_payload,
    }
    stdout.write(json.dumps(summary, indent=2) + "\n")
    return 0 if passed_count == len(cases) else 1


def _cmd_benchmark(args: argparse.Namespace, config: ToolkitConfig, stdout: TextIO) -> int:
    cases = load_benchmark_cases(Path(args.cases))
    provider_names = [item.strip() for item in str(args.providers).split(",") if item.strip()]
    if not provider_names:
        raise ValidationError("At least one provider name must be given to --providers")

    registry = build_default_registry(config)
    store = SQLiteStore(args.db)
    agents = [
        PromptAgent(name=f"bench-{name}", provider=registry.get(name)) for name in provider_names
    ]
    suite = EvaluationSuite([ContainsEvaluator(case_sensitive=False)])
    report = BenchmarkRunner(runner=AgentRunner(store=store)).run(agents, cases, suite)

    if args.format == "json":
        stdout.write(json.dumps(report.to_dict(), indent=2) + "\n")
    elif args.format == "markdown":
        stdout.write(format_markdown_report(report) + "\n")
    else:
        stdout.write(format_text_report(report) + "\n")
    return 0


def _cmd_runs(args: argparse.Namespace, stdout: TextIO) -> int:
    store = SQLiteStore(args.db)
    runs = store.list_runs(limit=args.limit, agent_name=args.agent)
    if args.json:
        stdout.write(json.dumps([run.to_dict() for run in runs], indent=2) + "\n")
    elif not runs:
        stdout.write("No runs found.\n")
    else:
        for run in runs:
            stdout.write(
                f"{run.run_id[:12]}  {run.status:<5}  {run.provider_name:<12}  "
                f"{run.latency_ms:>7.2f}ms  {run.agent_name}\n"
            )
    return 0


def _cmd_serve(args: argparse.Namespace, config: ToolkitConfig) -> int:
    try:
        import uvicorn
    except ImportError as exc:
        raise RuntimeError(
            "Uvicorn is not installed. Install with: pip install 'agentops-toolkit[api]'"
        ) from exc

    registry = build_default_registry(config)
    store = SQLiteStore(args.db)
    service = AgentOpsService(registry=registry, store=store)
    app = create_app(service)
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """CLI entrypoint returning a process exit code."""
    out = sys.stdout if stdout is None else stdout
    err = sys.stderr if stderr is None else stderr
    parser = build_parser()
    args = parser.parse_args(argv)
    config = ToolkitConfig.from_env()

    try:
        if args.command == "run":
            return _cmd_run(args, config, out)
        if args.command == "eval":
            return _cmd_eval(args, config, out)
        if args.command == "benchmark":
            return _cmd_benchmark(args, config, out)
        if args.command == "runs":
            return _cmd_runs(args, out)
        if args.command == "serve":
            return _cmd_serve(args, config)
    except (ToolkitError, OSError, RuntimeError) as exc:
        err.write(f"error: {exc}\n")
        return 1

    err.write(f"error: unknown command {args.command!r}\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
