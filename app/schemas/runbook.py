
from datetime import datetime
from uuid import UUID
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RunbookCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=1, max_length=100000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunbookChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    source: str
    section: str | None
    content: str
    metadata_json: dict[str, Any]
    created_at: datetime


class RunbookIngestionResponse(BaseModel):
    message: str
    total_chunks: int
    chunks: list[RunbookChunkResponse]
