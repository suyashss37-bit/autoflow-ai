"""Command-line entrypoint for AutoFlow AI."""

from __future__ import annotations

import argparse
import json

from autoflow_ai.api import run_server
from autoflow_ai.database import WorkflowStore
from autoflow_ai.processor import process_document
from autoflow_ai.workflow import route_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AutoFlow AI Document & Workflow CLI")
    parser.add_argument("--db", default="autoflow.db", help="Path to SQLite database")
    subparsers = parser.add_subparsers(dest="command", required=True)

    proc = subparsers.add_parser("process", help="Process and route a document")
    proc.add_argument("--title", required=True)
    proc.add_argument("--text", required=True)
    proc.add_argument("--no-external-ai", action="store_true")

    subparsers.add_parser("stats", help="Show workflow statistics")

    srv = subparsers.add_parser("serve", help="Start the REST API server")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8001)

    args = parser.parse_args(argv)
    store = WorkflowStore(args.db)

    if args.command == "process":
        doc = process_document(args.title, args.text, use_external_ai=not args.no_external_ai)
        decision = route_document(doc)
        doc_id = store.save_run(doc, decision)
        print(json.dumps({"document_id": doc_id, "document": doc.to_dict(), "workflow": decision.to_dict()}, indent=2))
        return 0

    if args.command == "stats":
        print(json.dumps(store.get_stats(), indent=2))
        return 0

    if args.command == "serve":
        server = run_server(host=args.host, port=args.port, db_path=args.db)
        print(f"AutoFlow AI listening on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.server_close()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
