"""Automated task-routing rules and workflow execution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from autoflow_ai.processor import ProcessedDocument


ROUTING_TABLE: dict[str, dict[str, object]] = {
    "finance_invoice": {"team": "Finance Operations", "sla_hours": 24},
    "it_support": {"team": "Engineering & IT Support", "sla_hours": 4},
    "hr_onboarding": {"team": "People Operations", "sla_hours": 48},
    "operations_procurement": {"team": "Procurement & Vendor Ops", "sla_hours": 24},
    "general_operations": {"team": "Operations Desk", "sla_hours": 48},
}


@dataclass(frozen=True)
class WorkflowDecision:
    """Routing decision and automated workflow actions for a processed document."""

    assigned_team: str
    sla_hours: int
    status: str
    triggered_actions: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "assigned_team": self.assigned_team,
            "sla_hours": self.sla_hours,
            "status": self.status,
            "triggered_actions": self.triggered_actions,
        }


def route_document(
    doc: ProcessedDocument,
    notifier: Callable[[str, ProcessedDocument], None] | None = None,
) -> WorkflowDecision:
    """Determine target team, SLA window, and automated workflow actions."""
    route = ROUTING_TABLE.get(doc.category, ROUTING_TABLE["general_operations"])
    base_sla = int(route["sla_hours"])
    sla_hours = max(2, base_sla // 2) if doc.urgency == "high" else base_sla

    actions = [
        f"assign_team:{route['team']}",
        f"set_sla_hours:{sla_hours}",
    ]
    if doc.urgency == "high":
        actions.append("escalate_priority_alert")
    if doc.action_items:
        actions.append(f"create_action_tasks:{len(doc.action_items)}")

    status = "escalated" if doc.urgency == "high" else "routed"

    if notifier is not None:
        notifier(str(route["team"]), doc)

    return WorkflowDecision(
        assigned_team=str(route["team"]),
        sla_hours=sla_hours,
        status=status,
        triggered_actions=actions,
    )
