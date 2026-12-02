# AutoFlow AI – API Documentation

## `GET /api/v1/health`
Returns service health status.
```json
{"status": "ok", "service": "autoflow-ai"}
```

## `POST /api/v1/documents/process`
Cleans, extracts entities, classifies, and routes a document, persisting the result in SQLite.

**Request Body:**
```json
{
  "title": "API Timeout Alert",
  "text": "Critical production server outage causing database timeout. Please investigate asap.",
  "use_external_ai": false
}
```

**Response (`201 Created`):**
```json
{
  "document_id": 1,
  "document": {
    "title": "API Timeout Alert",
    "category": "it_support",
    "urgency": "high",
    "confidence": 0.95
  },
  "workflow": {
    "assigned_team": "Engineering & IT Support",
    "sla_hours": 2,
    "status": "escalated",
    "triggered_actions": ["assign_team:Engineering & IT Support", "set_sla_hours:2", "escalate_priority_alert", "create_action_tasks:1"]
  }
}
```

## `GET /api/v1/workflows`
Returns recent workflow audit runs ordered by newest first.

## `GET /api/v1/stats`
Returns aggregate document counts, category breakdown, and escalated workflow totals.
