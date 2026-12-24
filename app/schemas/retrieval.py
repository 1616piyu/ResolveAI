
from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from datetime import datetime
from typing import Any


class RunbookSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=10000)
    limit: int = Field(default=5, ge=1, le=20)


class RunbookSearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    source: str
    content: str
    metadata_json: dict[str, Any]
    created_at: datetime


class RunbookSearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[RunbookSearchResult]
