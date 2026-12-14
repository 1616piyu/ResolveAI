
import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentStatusUpdate,
)

from app.services.incident_service import (
    IncidentPersistenceError,
    InvalidIncidentStatusTransition,
    create_incident,
    get_incident,
    list_incidents,
    update_incident_status,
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
        logger.exception("Incident creation failed")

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
        logger.exception("Incident listing failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve incidents. Please try again later.",
        ) from exc


# --------------------------------------------------
# Update incident status
# --------------------------------------------------

@router.patch(
    "/{incident_id}/status",
    response_model=IncidentResponse,
)
def change_incident_status(
    incident_id: UUID,
    status_update: IncidentStatusUpdate,
) -> IncidentResponse:

    try:
        updated_incident = update_incident_status(
            incident_id=incident_id,
            new_status=status_update.status,
        )

        if updated_incident is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        return updated_incident

    except InvalidIncidentStatusTransition as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except IncidentPersistenceError as exc:
        logger.exception(
            "Incident status update failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update incident status. Please try again later.",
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
        logger.exception(
            "Incident retrieval failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve incident. Please try again later.",
        ) from exc
