"""REST API server for AutoFlow AI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from autoflow_ai.database import WorkflowStore
from autoflow_ai.processor import process_document
from autoflow_ai.workflow import route_document


def create_handler(store: WorkflowStore) -> type[BaseHTTPRequestHandler]:
    """Create an HTTP request handler bound to a WorkflowStore instance."""

    class AutoFlowHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/v1/health":
                self._send_json(HTTPStatus.OK, {"status": "ok", "service": "autoflow-ai"})
            elif path == "/api/v1/workflows":
                self._send_json(HTTPStatus.OK, {"items": store.list_workflows()})
            elif path == "/api/v1/stats":
                self._send_json(HTTPStatus.OK, store.get_stats())
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path != "/api/v1/documents/process":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                payload = json.loads(raw)
                title = str(payload.get("title", ""))
                text = str(payload.get("text", ""))
                use_external_ai = bool(payload.get("use_external_ai", True))
                doc = process_document(title=title, raw_text=text, use_external_ai=use_external_ai)
                decision = route_document(doc)
                doc_id = store.save_run(doc, decision)
                self._send_json(
                    HTTPStatus.CREATED,
                    {
                        "document_id": doc_id,
                        "document": doc.to_dict(),
                        "workflow": decision.to_dict(),
                    },
                )
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    return AutoFlowHandler


def run_server(host: str = "127.0.0.1", port: int = 8001, db_path: str = "autoflow.db") -> ThreadingHTTPServer:
    """Instantiate and return a configured ThreadingHTTPServer."""
    store = WorkflowStore(db_path=db_path)
    return ThreadingHTTPServer((host, port), create_handler(store))
