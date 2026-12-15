
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.incident import Incident
from app.schemas.incident import IncidentCreate, IncidentResponse
from app.services.incident_classifier import classify_incident


logger = logging.getLogger(__name__)


# --------------------------------------------------
# Custom exceptions
# --------------------------------------------------

class IncidentPersistenceError(Exception):
    """Raised when an incident database operation fails."""


class InvalidIncidentStatusTransition(Exception):
    """Raised when an incident status transition is invalid."""


# --------------------------------------------------
# Allowed status transitions
# --------------------------------------------------

ALLOWED_STATUS_TRANSITIONS = {
    "received": {"investigating"},
    "investigating": {"identified"},
    "identified": {"mitigating", "investigating"},
    "mitigating": {"resolved", "investigating"},
    "resolved": set(),
}


# --------------------------------------------------
# Database model to response conversion
# --------------------------------------------------

def _to_incident_response(
    incident: Incident,
) -> IncidentResponse:
    """Convert a database Incident into an API response."""

    return IncidentResponse(
        id=incident.id,
        title=incident.title,
        description=incident.description,
        service=incident.service,
        severity=incident.severity,
        category=incident.category,
        status=incident.status,
        created_at=incident.created_at,
    )


# --------------------------------------------------
# Create incident with automatic classification
# --------------------------------------------------

def create_incident(
    incident_data: IncidentCreate,
) -> IncidentResponse:
    """Classify and persist a new incident in PostgreSQL."""

    try:
        classification = classify_incident(
            title=incident_data.title,
            description=incident_data.description,
            service=incident_data.service,
        )

        logger.info(
            "Incident classified as '%s' using keywords: %s",
            classification.category,
            classification.matched_keywords,
        )

        with SessionLocal() as db:
            new_incident = Incident(
                title=incident_data.title,
                description=incident_data.description,
                service=incident_data.service,
                severity=incident_data.severity,
                category=classification.category,
            )

            db.add(new_incident)
            db.commit()
            db.refresh(new_incident)

            return _to_incident_response(new_incident)

    except SQLAlchemyError as exc:
        logger.exception("Database error while creating incident")

        raise IncidentPersistenceError(
            "Unable to create incident due to a database error."
        ) from exc


# --------------------------------------------------
# Retrieve incident
# --------------------------------------------------

def get_incident(
    incident_id: UUID,
) -> IncidentResponse | None:
    """Retrieve an incident by its UUID."""

    try:
        with SessionLocal() as db:
            incident = db.get(Incident, incident_id)

            if incident is None:
                return None

            return _to_incident_response(incident)

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while retrieving incident %s",
            incident_id,
        )

        raise IncidentPersistenceError(
            "Unable to retrieve incident due to a database error."
        ) from exc


# --------------------------------------------------
# List incidents with pagination
# --------------------------------------------------

def list_incidents(
    limit: int = 10,
    offset: int = 0,
) -> list[IncidentResponse]:
    """Retrieve incidents using pagination."""

    try:
        with SessionLocal() as db:
            statement = (
                select(Incident)
                .order_by(Incident.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            incidents = db.scalars(statement).all()

            return [
                _to_incident_response(incident)
                for incident in incidents
            ]

    except SQLAlchemyError as exc:
        logger.exception("Database error while listing incidents")

        raise IncidentPersistenceError(
            "Unable to list incidents due to a database error."
        ) from exc


# --------------------------------------------------
# Update incident status
# --------------------------------------------------

def update_incident_status(
    incident_id: UUID,
    new_status: str,
) -> IncidentResponse | None:
    """
    Update an incident status after validating its transition.

    Returns None if the incident does not exist.
    Raises InvalidIncidentStatusTransition for invalid transitions.
    Raises IncidentPersistenceError for database failures.
    """

    try:
        with SessionLocal() as db:
            incident = db.get(Incident, incident_id)

            if incident is None:
                return None

            current_status = incident.status

            allowed_statuses = ALLOWED_STATUS_TRANSITIONS.get(
                current_status,
                set(),
            )

            if new_status not in allowed_statuses:
                raise InvalidIncidentStatusTransition(
                    f"Cannot transition incident from "
                    f"'{current_status}' to '{new_status}'."
                )

            incident.status = new_status

            db.commit()
            db.refresh(incident)

            return _to_incident_response(incident)

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while updating incident status for %s",
            incident_id,
        )

        raise IncidentPersistenceError(
            "Unable to update incident status due to a database error."
        ) from exc
