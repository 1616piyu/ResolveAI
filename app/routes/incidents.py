
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from app.schemas.incident import IncidentCreate, IncidentResponse
from app.services.incident_service import (
    create_incident,
    get_incident,
    list_incidents,
)


router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
)


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_incident(
    incident: IncidentCreate,
) -> IncidentResponse:

    return create_incident(incident)


@router.get("", response_model=list[IncidentResponse])
def read_all_incidents(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[IncidentResponse]:
    return list_incidents(limit=limit, offset=offset)



@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
)
def read_incident(
    incident_id: UUID,
) -> IncidentResponse:

    incident = get_incident(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )

    return incident
