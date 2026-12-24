"""Optional FastAPI application factory for AgentOps Toolkit."""

from typing import Any

from agentops_toolkit.api.service import AgentOpsService
from agentops_toolkit.benchmark import BenchmarkCase
from agentops_toolkit.core.errors import NotFoundError, ValidationError


def create_app(service: AgentOpsService) -> Any:
    """Create a FastAPI app wrapping the given AgentOpsService instance."""
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:
        raise RuntimeError(
            "FastAPI extras are not installed. Install with: pip install 'agentops-toolkit[api]'"
        ) from exc

    class RunRequestBody(BaseModel):
        prompt: str
        provider: str = "mock"
        agent_name: str = "default"
        system_prompt: str | None = None
        model: str | None = None
        temperature: float = 0.0
        metadata: dict[str, Any] = Field(default_factory=dict)

    class EvalRequestBody(BaseModel):
        run_id: str
        evaluators: list[str] = Field(default_factory=lambda: ["contains"])
        expected: str | None = None
        evaluator_configs: dict[str, dict[str, Any]] = Field(default_factory=dict)

    class BenchmarkCaseBody(BaseModel):
        id: str | None = None
        prompt: str
        expected: str | None = None
        metadata: dict[str, Any] = Field(default_factory=dict)

    class BenchmarkRequestBody(BaseModel):
        providers: list[str]
        cases: list[BenchmarkCaseBody]
        evaluators: list[str] = Field(default_factory=lambda: ["contains"])

    app = FastAPI(title="AgentOps Toolkit API", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/providers")
    def list_providers() -> dict[str, list[str]]:
        return {"providers": service.list_providers()}

    @app.post("/runs")
    def create_run(body: RunRequestBody) -> dict[str, Any]:
        try:
            record = service.execute_run(
                prompt=body.prompt,
                provider_name=body.provider,
                agent_name=body.agent_name,
                system_prompt=body.system_prompt,
                model=body.model,
                temperature=body.temperature,
                metadata=body.metadata,
            )
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return record.to_dict()

    @app.get("/runs")
    def list_runs(limit: int = 50, agent_name: str | None = None) -> dict[str, Any]:
        runs = service.list_runs(limit=limit, agent_name=agent_name)
        return {"runs": [run.to_dict() for run in runs]}

    @app.get("/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        try:
            record = service.get_run(run_id)
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return record.to_dict()

    @app.post("/evaluations")
    def create_evaluation(body: EvalRequestBody) -> dict[str, Any]:
        try:
            report = service.evaluate_run(
                run_id=body.run_id,
                evaluator_names=body.evaluators,
                expected=body.expected,
                evaluator_configs=body.evaluator_configs,
            )
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return report.to_dict()

    @app.post("/benchmarks")
    def create_benchmark(body: BenchmarkRequestBody) -> dict[str, Any]:
        cases = [
            BenchmarkCase(
                case_id=item.id or f"case-{index + 1}",
                prompt=item.prompt,
                expected=item.expected,
                metadata=item.metadata,
            )
            for index, item in enumerate(body.cases)
        ]
        try:
            return service.run_benchmark(
                provider_names=body.providers,
                cases=cases,
                evaluator_names=body.evaluators,
            )
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app
