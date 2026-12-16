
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
