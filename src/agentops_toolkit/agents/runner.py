"""Instrumented agent runner coordinating tracing, metrics, and persistence."""

from __future__ import annotations

import time
import uuid
from typing import Any

from agentops_toolkit.agents.base import BaseAgent
from agentops_toolkit.core.models import AgentRun, TokenUsage
from agentops_toolkit.core.protocols import RunStore
from agentops_toolkit.observability.logging import StructuredLogger
from agentops_toolkit.observability.metrics import MetricsCollector
from agentops_toolkit.observability.tracing import Tracer


class AgentRunner:
    """Executes agents while capturing traces, metrics, logs, and stored runs."""

    def __init__(
        self,
        *,
        store: RunStore | None = None,
        tracer: Tracer | None = None,
        metrics: MetricsCollector | None = None,
        logger: StructuredLogger | None = None,
    ) -> None:
        self.store = store
        self.tracer = tracer
        self.metrics = metrics
        self.logger = logger

    def run(
        self,
        agent: BaseAgent,
        prompt: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> AgentRun:
        """Execute an agent invocation, persist it if configured, and return the record."""
        run_id = uuid.uuid4().hex
        run_metadata = dict(metadata) if metadata is not None else {}
        trace_id: str | None = None
        start = time.perf_counter()

        if self.tracer is not None:
            with self.tracer.span(
                "agent.run",
                attributes={"agent.name": agent.name, "provider.name": agent.provider.name},
            ) as span:
                trace_id = span.trace_id
                record = self._execute(agent, prompt, run_id, trace_id, run_metadata, start)
                span.set_attribute("run.id", record.run_id)
                span.set_attribute("run.status", record.status)
                span.set_attribute("run.latency_ms", record.latency_ms)
                if record.error is not None:
                    span.set_error(record.error)
        else:
            record = self._execute(agent, prompt, run_id, trace_id, run_metadata, start)

        self._record_telemetry(record)
        if self.store is not None:
            self.store.save_run(record)
        return record

    def _execute(
        self,
        agent: BaseAgent,
        prompt: str,
        run_id: str,
        trace_id: str | None,
        metadata: dict[str, Any],
        start: float,
    ) -> AgentRun:
        try:
            response = agent.invoke(prompt, metadata=metadata)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return AgentRun(
                run_id=run_id,
                agent_name=agent.name,
                provider_name=agent.provider.name,
                model=agent.provider.default_model,
                prompt=prompt,
                output="",
                latency_ms=elapsed_ms,
                usage=TokenUsage(),
                status="error",
                error=f"{type(exc).__name__}: {exc}",
                trace_id=trace_id,
                metadata=metadata,
            )

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        latency_ms = max(elapsed_ms, response.latency_ms)
        return AgentRun(
            run_id=run_id,
            agent_name=agent.name,
            provider_name=response.provider,
            model=response.model,
            prompt=prompt,
            output=response.content,
            latency_ms=latency_ms,
            usage=response.usage,
            status="ok",
            error=None,
            trace_id=trace_id,
            metadata=metadata,
        )

    def _record_telemetry(self, record: AgentRun) -> None:
        if self.metrics is not None:
            tags = {
                "agent": record.agent_name,
                "provider": record.provider_name,
                "status": record.status,
            }
            self.metrics.increment("agent.runs.total", tags=tags)
            self.metrics.observe("agent.runs.latency_ms", record.latency_ms, tags=tags)
            self.metrics.increment(
                "agent.runs.tokens",
                value=float(record.usage.total_tokens),
                tags=tags,
            )

        if self.logger is not None:
            level = "ERROR" if record.status == "error" else "INFO"
            self.logger.log(
                level,
                "agent_run_completed",
                run_id=record.run_id,
                agent_name=record.agent_name,
                provider=record.provider_name,
                model=record.model,
                status=record.status,
                latency_ms=round(record.latency_ms, 3),
                total_tokens=record.usage.total_tokens,
                trace_id=record.trace_id,
            )
