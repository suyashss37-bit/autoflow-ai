"""Automated tests for AutoFlow AI."""

from __future__ import annotations

import http.client
import json
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from autoflow_ai.api import create_handler  # noqa: E402
from autoflow_ai.cli import main as cli_main  # noqa: E402
from autoflow_ai.database import WorkflowStore  # noqa: E402
from autoflow_ai.processor import clean_text, process_document  # noqa: E402
from autoflow_ai.workflow import route_document  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


def test_clean_text_and_validation() -> None:
    cleaned = clean_text("  Hello\tWorld  \r\n\r\n  Second   line \x00 ")
    assert cleaned == "Hello World\nSecond line"
    try:
        clean_text("   ")
        raise AssertionError("Expected ValueError for empty input")
    except ValueError:
        pass


def test_process_and_route_invoice() -> None:
    raw = (
        "Urgent invoice payment overdue for USD 4,500.00 due 2026-09-15. "
        "Please verify billing details with accounts@acme.com immediately."
    )
    doc = process_document("Vendor Invoice #104", raw, use_external_ai=False)
    assert doc.category == "finance_invoice"
    assert doc.urgency == "high"
    assert "accounts@acme.com" in doc.emails
    assert any("4,500.00" in amt for amt in doc.amounts)
    assert "2026-09-15" in doc.dates
    assert len(doc.action_items) >= 1

    notified: list[str] = []
    decision = route_document(doc, notifier=lambda team, _doc: notified.append(team))
    assert decision.assigned_team == "Finance Operations"
    assert decision.status == "escalated"
    assert decision.sla_hours == 12
    assert "escalate_priority_alert" in decision.triggered_actions
    assert notified == ["Finance Operations"]


def test_database_and_rest_api_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_autoflow.db"
        store = WorkflowStore(db_path)
        server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(store))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/api/v1/health")
            resp = conn.getresponse()
            assert resp.status == 200
            assert json.loads(resp.read().decode())["status"] == "ok"

            payload = json.dumps(
                {
                    "title": "API Timeout Alert",
                    "text": "Critical production server outage causing database timeout. Please investigate asap.",
                    "use_external_ai": False,
                }
            )
            conn.request("POST", "/api/v1/documents/process", body=payload, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            assert resp.status == 201
            body = json.loads(resp.read().decode())
            assert body["document"]["category"] == "it_support"
            assert body["workflow"]["assigned_team"] == "Engineering & IT Support"

            conn.request("GET", "/api/v1/stats")
            resp = conn.getresponse()
            stats = json.loads(resp.read().decode())
            assert stats["total_documents"] == 1
            assert stats["escalated_workflows"] == 1

            conn.request("GET", "/api/v1/workflows")
            resp = conn.getresponse()
            workflows = json.loads(resp.read().decode())["items"]
            assert len(workflows) == 1
            assert workflows[0]["title"] == "API Timeout Alert"
            conn.close()
        finally:
            server.shutdown()
            server.server_close()


def test_cli_flow() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "cli.db")
        rc = cli_main(
            [
                "--db",
                db_path,
                "process",
                "--title",
                "Candidate Offer",
                "--text",
                "Please schedule onboarding and payroll setup for candidate@example.com.",
                "--no-external-ai",
            ]
        )
        assert rc == 0
        assert cli_main(["--db", db_path, "stats"]) == 0


def run_all() -> None:
    for fn in (
        test_clean_text_and_validation,
        test_process_and_route_invoice,
        test_database_and_rest_api_roundtrip,
        test_cli_flow,
    ):
        fn()
        print(f"PASS: {fn.__name__}")


if __name__ == "__main__":
    run_all()
