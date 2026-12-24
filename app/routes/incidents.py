
import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import text
from app.agents.graph import investigation_graph

from app.schemas.incident import (
    InvestigationResponse,
    InvestigationHistoryResponse,
)

from app.database import SessionLocal
from app.models.incident import Incident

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

from app.services.incident_retrieval import (
    retrieve_similar_incidents,
)
from app.services.investigation_service import (
    InvestigationPersistenceError,
    save_investigation,
    list_investigations,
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
# Retrieve similar incidents
# --------------------------------------------------

@router.get(
    "/{incident_id}/similar",
)
def read_similar_incidents(
    incident_id: UUID,
    limit: int = Query(default=5, ge=1, le=20),
) -> dict:

    db = SessionLocal()

    try:
        print(
            "API DATABASE:",
            db.execute(
                text("SELECT current_database()")
            ).scalar(),
        )

        print(
            "API INCIDENT COUNT:",
            db.query(Incident).count(),
        )

        incident = db.get(Incident, incident_id)

        if incident is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found.",
            )

        results = retrieve_similar_incidents(
            db=db,
            incident_id=incident_id,
            limit=limit,
        )

        return {
            "incident_id": incident_id,
            "total_results": len(results),
            "results": results,
        }

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Similar incident retrieval failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve similar incidents.",
        ) from exc

    finally:
        db.close()


# --------------------------------------------------
# Run AI incident investigation
# --------------------------------------------------

@router.post(
    "/{incident_id}/investigate",
    response_model=InvestigationResponse,
)
def investigate_incident(
    incident_id: UUID,
) -> InvestigationResponse:

    try:
        # 1. Verify that the incident exists.
        incident = get_incident(incident_id)

        if incident is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found.",
            )

        # 2. Execute the AI investigation graph.
        result = investigation_graph.invoke(
            {"incident_id": str(incident_id)}
        )

        # 3. Persist the investigation result.
        save_investigation(
            incident_id=incident_id,
            investigation_data=result,
        )

        # 4. Return the investigation response.
        return InvestigationResponse(
            incident_id=incident_id,
            investigation_status=result.get(
                "investigation_status",
                "unknown",
            ),
            root_cause=result.get("root_cause"),
            confidence=result.get("confidence"),
            hypotheses=result.get("hypotheses", []),
            evidence=result.get("evidence", []),
            missing_evidence=result.get("missing_evidence", []),
            recommended_actions=result.get(
                "recommended_actions",
                [],
            ),
            errors=result.get("errors", []),
        )

    except HTTPException:
        raise

    except InvestigationPersistenceError as exc:
        logger.exception(
            "Investigation persistence failed for incident %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Investigation completed, but its result could not be saved.",
        ) from exc

    except IncidentPersistenceError as exc:
        logger.exception(
            "Incident lookup failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify incident. Please try again later.",
        ) from exc

    except Exception as exc:
        logger.exception(
            "Incident investigation failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to investigate incident. Please try again later.",
        ) from exc

# --------------------------------------------------
# Retrieve investigation history
# --------------------------------------------------

@router.get(
    "/{incident_id}/investigations",
    response_model=list[InvestigationHistoryResponse],
)
def read_investigation_history(
    incident_id: UUID,
) -> list[InvestigationHistoryResponse]:

    try:
        # Verify that the incident exists.
        incident = get_incident(incident_id)

        if incident is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found.",
            )

        # Retrieve all investigations for this incident.
        investigations = list_investigations(incident_id)

        return [
            InvestigationHistoryResponse.model_validate(item)
            for item in investigations
        ]

    except HTTPException:
        raise

    except IncidentPersistenceError as exc:
        logger.exception(
            "Incident lookup failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify incident. Please try again later.",
        ) from exc

    except InvestigationPersistenceError as exc:
        logger.exception(
            "Investigation history retrieval failed for ID %s",
            incident_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve investigation history.",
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
