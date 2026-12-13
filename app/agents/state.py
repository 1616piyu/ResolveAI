
from typing import TypedDict


class InvestigationState(TypedDict, total=False):
    # Incident details
    incident_id: str
    title: str
    description: str
    service: str
    severity: str

    # Evidence collected during investigation
    logs: list[str]
    runbook_context: list[str]
    similar_incidents: list[str]

    # Investigation findings
    hypotheses: list[str]
    root_cause: str
    confidence: float
    evidence: list[str]
    recommended_actions: list[str]
