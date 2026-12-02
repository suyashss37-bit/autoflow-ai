"""SQLite persistence layer for processed documents and workflow audit trails."""

from __future__ import annotations

import contextlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from autoflow_ai.processor import ProcessedDocument
from autoflow_ai.workflow import WorkflowDecision


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    urgency TEXT NOT NULL,
    confidence REAL NOT NULL,
    summary TEXT NOT NULL,
    entities_json TEXT NOT NULL,
    analysis_mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflow_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    assigned_team TEXT NOT NULL,
    sla_hours INTEGER NOT NULL,
    status TEXT NOT NULL,
    actions_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (id)
);
"""


class WorkflowStore:
    """Manages SQLite storage for AutoFlow AI records."""

    def __init__(self, db_path: str | Path = "autoflow.db") -> None:
        self.db_path = str(db_path)
        self._init_db()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def save_run(self, doc: ProcessedDocument, decision: WorkflowDecision) -> int:
        now = datetime.now(timezone.utc).isoformat()
        entities = json.dumps(
            {
                "emails": doc.emails,
                "amounts": doc.amounts,
                "dates": doc.dates,
                "action_items": doc.action_items,
            }
        )
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO documents
                    (title, category, urgency, confidence, summary, entities_json, analysis_mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.title,
                    doc.category,
                    doc.urgency,
                    doc.confidence,
                    doc.summary,
                    entities,
                    doc.analysis_mode,
                    now,
                ),
            )
            document_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO workflow_runs
                    (document_id, assigned_team, sla_hours, status, actions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    decision.assigned_team,
                    decision.sla_hours,
                    decision.status,
                    json.dumps(decision.triggered_actions),
                    now,
                ),
            )
            return document_id

    def list_workflows(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    d.id AS document_id,
                    d.title,
                    d.category,
                    d.urgency,
                    d.confidence,
                    d.summary,
                    d.entities_json,
                    w.assigned_team,
                    w.sla_hours,
                    w.status,
                    w.actions_json,
                    w.created_at
                FROM documents d
                JOIN workflow_runs w ON w.document_id = d.id
                ORDER BY d.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            results.append(
                {
                    "document_id": row["document_id"],
                    "title": row["title"],
                    "category": row["category"],
                    "urgency": row["urgency"],
                    "confidence": row["confidence"],
                    "summary": row["summary"],
                    "entities": json.loads(row["entities_json"]),
                    "assigned_team": row["assigned_team"],
                    "sla_hours": row["sla_hours"],
                    "status": row["status"],
                    "triggered_actions": json.loads(row["actions_json"]),
                    "created_at": row["created_at"],
                }
            )
        return results

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            by_cat = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM documents GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
            escalated = conn.execute(
                "SELECT COUNT(*) FROM workflow_runs WHERE status = 'escalated'"
            ).fetchone()[0]

        return {
            "total_documents": int(total),
            "escalated_workflows": int(escalated),
            "by_category": {row["category"]: int(row["cnt"]) for row in by_cat},
        }
