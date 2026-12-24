
from typing import Any, TypedDict


class InvestigationState(TypedDict, total=False):
    # Incident details
    incident_id: str
    title: str
    description: str
    service: str
    severity: str
    category: str
    status: str

    # Evidence collected
    logs: list[str]
    runbook_context: list[dict[str, Any]]
    similar_incidents: list[dict[str, Any]]

    # AI investigation findings
    hypotheses: list[str]
    root_cause: str
    confidence: float
    evidence: list[str]
    missing_evidence: list[str]

    # AI remediation recommendations
    recommended_actions: list[str]

    # Workflow tracking
    investigation_status: str
    errors: list[str]