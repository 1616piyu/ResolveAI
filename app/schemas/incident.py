
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


IncidentStatus = Literal[
    "received",
    "investigating",
    "identified",
    "mitigating",
    "resolved",
]

IncidentCategory = Literal[
    "authentication",
    "database",
    "network",
    "deployment",
    "infrastructure",
    "application",
    "unknown",
]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=2000)
    service: str = Field(min_length=2, max_length=100)
    severity: Literal["low", "medium", "high", "critical"]


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus


class ClassificationDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matched_keywords: list[str] = Field(default_factory=list)
    explanation: str
    scores: list[tuple[IncidentCategory, int]] = Field(
        default_factory=list
    )
    tied_categories: list[IncidentCategory] = Field(
        default_factory=list
    )


class IncidentResponse(BaseModel):
    id: UUID
    title: str
    description: str
    service: str
    severity: str
    category: IncidentCategory
    classification_details: ClassificationDetails
    status: IncidentStatus
    created_at: datetime


class InvestigationResponse(BaseModel):
    incident_id: UUID
    investigation_status: str
    root_cause: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    hypotheses: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

class InvestigationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    investigation_status: str
    root_cause: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    hypotheses: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    created_at: datetime