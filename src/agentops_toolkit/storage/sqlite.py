"""SQLite RunStore implementation using parameterized SQL queries."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from agentops_toolkit.core.errors import StorageError
from agentops_toolkit.core.models import (
    AgentRun,
    EvaluationReport,
    EvaluationResult,
    RunStatus,
    TokenUsage,
    utc_now_iso,
)

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt TEXT NOT NULL,
    output TEXT NOT NULL,
    latency_ms REAL NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    status TEXT NOT NULL,
    error TEXT,
    created_at TEXT NOT NULL,
    trace_id TEXT,
    metadata_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_agent_name ON runs(agent_name);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    average_score REAL NOT NULL,
    results_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_evaluations_run_id ON evaluations(run_id);
"""


class SQLiteStore:
    """Durable SQLite persistence backend for runs and evaluation reports."""

    def __init__(self, db_path: str | Path = "agentops.db") -> None:
        self.db_path = str(db_path)
        self._persistent_conn: sqlite3.Connection | None = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._persistent_conn = self._open_connection()
        self._init_schema()

    def _open_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        if self.db_path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _get_connection(self) -> tuple[sqlite3.Connection, bool]:
        if self._persistent_conn is not None:
            return self._persistent_conn, False
        return self._open_connection(), True

    def _init_schema(self) -> None:
        conn, should_close = self._get_connection()
        try:
            conn.executescript(_SCHEMA_SQL)
            conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to initialize SQLite schema: {exc}") from exc
        finally:
            if should_close:
                conn.close()

    def close(self) -> None:
        """Close the underlying connection when using an in-memory SQLite database."""
        if self._persistent_conn is not None:
            self._persistent_conn.close()
            self._persistent_conn = None

    def save_run(self, run: AgentRun) -> None:
        conn, should_close = self._get_connection()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (
                    run_id, agent_name, provider_name, model, prompt, output,
                    latency_ms, prompt_tokens, completion_tokens, status, error,
                    created_at, trace_id, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.agent_name,
                    run.provider_name,
                    run.model,
                    run.prompt,
                    run.output,
                    run.latency_ms,
                    run.usage.prompt_tokens,
                    run.usage.completion_tokens,
                    run.status,
                    run.error,
                    run.created_at,
                    run.trace_id,
                    json.dumps(run.metadata),
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save run {run.run_id}: {exc}") from exc
        finally:
            if should_close:
                conn.close()

    def get_run(self, run_id: str) -> AgentRun | None:
        conn, should_close = self._get_connection()
        try:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to fetch run {run_id}: {exc}") from exc
        finally:
            if should_close:
                conn.close()
        return None if row is None else self._row_to_run(row)

    def list_runs(self, limit: int = 50, agent_name: str | None = None) -> list[AgentRun]:
        if limit <= 0:
            return []
        conn, should_close = self._get_connection()
        try:
            if agent_name is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM runs
                    WHERE agent_name = ?
                    ORDER BY created_at DESC, rowid DESC
                    LIMIT ?
                    """,
                    (agent_name, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM runs
                    ORDER BY created_at DESC, rowid DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list runs: {exc}") from exc
        finally:
            if should_close:
                conn.close()
        return [self._row_to_run(row) for row in rows]

    def save_evaluation(self, report: EvaluationReport) -> None:
        conn, should_close = self._get_connection()
        try:
            conn.execute(
                """
                INSERT INTO evaluations (run_id, passed, average_score, results_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    report.run_id,
                    1 if report.passed else 0,
                    report.average_score,
                    json.dumps([result.to_dict() for result in report.results]),
                    utc_now_iso(),
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save evaluation for run {report.run_id}: {exc}") from exc
        finally:
            if should_close:
                conn.close()

    def list_evaluations(self, run_id: str) -> list[EvaluationReport]:
        conn, should_close = self._get_connection()
        try:
            rows = conn.execute(
                """
                SELECT run_id, passed, average_score, results_json
                FROM evaluations
                WHERE run_id = ?
                ORDER BY id ASC
                """,
                (run_id,),
            ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list evaluations for run {run_id}: {exc}") from exc
        finally:
            if should_close:
                conn.close()
        return [self._row_to_evaluation(row) for row in rows]

    @staticmethod
    def _row_to_run(row: sqlite3.Row) -> AgentRun:
        raw_status = str(row["status"])
        status: RunStatus = "error" if raw_status == "error" else "ok"
        raw_meta: Any = json.loads(str(row["metadata_json"]))
        metadata = dict(raw_meta) if isinstance(raw_meta, dict) else {}
        return AgentRun(
            run_id=str(row["run_id"]),
            agent_name=str(row["agent_name"]),
            provider_name=str(row["provider_name"]),
            model=str(row["model"]),
            prompt=str(row["prompt"]),
            output=str(row["output"]),
            latency_ms=float(row["latency_ms"]),
            usage=TokenUsage(
                prompt_tokens=int(row["prompt_tokens"]),
                completion_tokens=int(row["completion_tokens"]),
            ),
            status=status,
            error=str(row["error"]) if row["error"] is not None else None,
            created_at=str(row["created_at"]),
            trace_id=str(row["trace_id"]) if row["trace_id"] is not None else None,
            metadata=metadata,
        )

    @staticmethod
    def _row_to_evaluation(row: sqlite3.Row) -> EvaluationReport:
        raw_results: Any = json.loads(str(row["results_json"]))
        results: list[EvaluationResult] = []
        if isinstance(raw_results, list):
            for item in raw_results:
                if isinstance(item, dict):
                    raw_details = item.get("details")
                    details = dict(raw_details) if isinstance(raw_details, dict) else {}
                    results.append(
                        EvaluationResult(
                            evaluator=str(item["evaluator"]),
                            passed=bool(item["passed"]),
                            score=float(item["score"]),
                            reason=str(item["reason"]),
                            details=details,
                        )
                    )
        return EvaluationReport(
            run_id=str(row["run_id"]),
            results=tuple(results),
            passed=bool(row["passed"]),
            average_score=float(row["average_score"]),
        )
