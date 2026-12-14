
import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.incident import IncidentCreate, IncidentResponse
from app.services.incident_service import (
    IncidentPersistenceError,
    create_incident,
    get_incident,
    list_incidents,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
)


# --------------------------------------------------
# Create incident
# --------------------------------------------------

@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_incident(
    incident: IncidentCreate,
) -> IncidentResponse:

    try:
        return create_incident(incident)

    except IncidentPersistenceError as exc:
        logger.error("Incident creation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create incident. Please try again later.",
        ) from exc


# --------------------------------------------------
# List incidents
# --------------------------------------------------

@router.get(
    "",
    response_model=list[IncidentResponse],
)
def read_all_incidents(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[IncidentResponse]:

    try:
        return list_incidents(
            limit=limit,
            offset=offset,
        )

    except IncidentPersistenceError as exc:
        logger.error("Incident listing failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve incidents. Please try again later.",
        ) from exc


# --------------------------------------------------
# Retrieve incident by ID
# --------------------------------------------------

@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
)
def read_incident(
    incident_id: UUID,
) -> IncidentResponse:

    try:
        incident = get_incident(incident_id)

        if incident is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        return incident

    except IncidentPersistenceError as exc:
        logger.error(
            "Incident retrieval failed for ID %s",
            incident_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve incident. Please try again later.",
        ) from exc
