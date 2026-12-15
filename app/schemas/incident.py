
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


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


class IncidentResponse(BaseModel):
    id: UUID
    title: str
    description: str
    service: str
    severity: str
    category: IncidentCategory
    status: IncidentStatus
    created_at: datetime
