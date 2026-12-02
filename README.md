# AutoFlow AI – Intelligent Document & Workflow Automation System

AutoFlow AI is a Python-based AI document processing and workflow automation application designed to ingest operational documents, extract structured entities, classify intent and urgency, route tasks to target teams, and persist audit trails in a relational SQLite database.

## Key Features
- **AI-Assisted Document Processing**: Cleans raw text, extracts emails, monetary amounts, dates, and action items, and supports optional external AI API enrichment (`OPENAI_API_KEY`) with deterministic local NLP fallback.
- **Automated Workflow Routing**: Evaluates document category and urgency to assign target business/engineering teams, compute SLAs, and trigger escalation actions.
- **SQLite Database Persistence**: Stores processed documents, extracted metadata, and workflow execution history with parameterized SQL queries.
- **REST API & CLI**: Exposes HTTP endpoints (`/api/v1/documents/process`, `/api/v1/workflows`, `/api/v1/stats`, `/api/v1/health`) and a command-line interface.
- **Automated Testing**: Includes unit and API integration tests covering validation, routing, database persistence, and CLI execution.

## Project Structure
```text
autoflow-ai/
├── src/autoflow_ai/
│   ├── processor.py   # Text cleaning, entity extraction, AI classification & summary
│   ├── workflow.py    # Automated task-routing rules and SLA escalation logic
│   ├── database.py    # SQLite schema and query store
│   ├── api.py         # REST API endpoints
│   └── cli.py         # CLI runner
├── tests/
│   └── test_autoflow.py
├── docs/
│   └── API.md
└── pyproject.toml
```

## Quick Start
```bash
# Run automated test suite
python tests/test_autoflow.py

# Process a sample document via CLI
PYTHONPATH=src python -m autoflow_ai.cli process --title "Vendor Invoice" --text "Urgent invoice payment overdue for USD 2,500.00. Please verify with billing@vendor.com." --no-external-ai

# Start REST API server
PYTHONPATH=src python -m autoflow_ai.cli serve --port 8001
```

See [docs/API.md](docs/API.md) for endpoint contracts and sample payloads.
