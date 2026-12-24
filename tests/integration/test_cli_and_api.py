"""Integration tests for CLI commands and FastAPI service endpoints."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from agentops_toolkit.api import AgentOpsService, create_app
from agentops_toolkit.cli import main as cli_main
from agentops_toolkit.providers import MockProvider, ProviderRegistry
from agentops_toolkit.storage import InMemoryStore

pytestmark = pytest.mark.integration

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_cli_run_eval_benchmark_and_runs(tmp_path: Path) -> None:
    db_path = str(tmp_path / "cli.db")

    run_out = io.StringIO()
    run_err = io.StringIO()
    code = cli_main(
        [
            "run",
            "--prompt",
            "What is the capital of France?",
            "--provider",
            "mock",
            "--db",
            db_path,
            "--json",
        ],
        stdout=run_out,
        stderr=run_err,
    )
    assert code == 0, run_err.getvalue()
    run_payload = json.loads(run_out.getvalue())
    assert "Paris" in run_payload["output"]

    eval_out = io.StringIO()
    code = cli_main(
        [
            "eval",
            "--dataset",
            str(FIXTURES / "eval_dataset.json"),
            "--provider",
            "mock",
            "--db",
            db_path,
        ],
        stdout=eval_out,
    )
    assert code == 0
    eval_payload = json.loads(eval_out.getvalue())
    assert eval_payload["passed"] == 2

    bench_out = io.StringIO()
    code = cli_main(
        [
            "benchmark",
            "--cases",
            str(FIXTURES / "benchmark_cases.json"),
            "--providers",
            "mock,mock-fast",
            "--format",
            "markdown",
            "--db",
            db_path,
        ],
        stdout=bench_out,
    )
    assert code == 0
    assert "| bench-mock |" in bench_out.getvalue()

    runs_out = io.StringIO()
    code = cli_main(["runs", "--db", db_path, "--json"], stdout=runs_out)
    assert code == 0
    runs_payload = json.loads(runs_out.getvalue())
    assert len(runs_payload) == 7  # 1 run + 2 eval + 4 benchmark


def test_fastapi_endpoints() -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi is not None

    registry = ProviderRegistry()
    registry.register(
        MockProvider(
            name="mock",
            model="mock-v1",
            responses={"What is the capital of France?": "Paris"},
        )
    )
    service = AgentOpsService(registry=registry, store=InMemoryStore())
    client = testclient.TestClient(create_app(service))

    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/providers").json() == {"providers": ["mock"]}

    run_resp = client.post(
        "/runs",
        json={"prompt": "What is the capital of France?", "provider": "mock"},
    )
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]
    assert client.get(f"/runs/{run_id}").status_code == 200
    assert client.get("/runs/does-not-exist").status_code == 404

    eval_resp = client.post(
        "/evaluations",
        json={"run_id": run_id, "evaluators": ["contains"], "expected": "paris"},
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()["passed"] is True

    bench_resp = client.post(
        "/benchmarks",
        json={
            "providers": ["mock"],
            "cases": [
                {"id": "c1", "prompt": "What is the capital of France?", "expected": "Paris"}
            ],
            "evaluators": ["contains"],
        },
    )
    assert bench_resp.status_code == 200
    assert bench_resp.json()["summaries"][0]["pass_rate"] == 1.0
