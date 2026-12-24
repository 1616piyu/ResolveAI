
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.incident import Incident
from app.schemas.incident import IncidentCreate, IncidentResponse
from app.services.incident_classifier import classify_incident
from app.services.incident_embedding import generate_incident_embedding


logger = logging.getLogger(__name__)


class IncidentPersistenceError(Exception):
    """Raised when an incident database operation fails."""


class InvalidIncidentStatusTransition(Exception):
    """Raised when an incident status transition is invalid."""


ALLOWED_STATUS_TRANSITIONS = {
    "received": {"investigating"},
    "investigating": {"identified"},
    "identified": {"mitigating", "investigating"},
    "mitigating": {"resolved", "investigating"},
    "resolved": set(),
}


def _to_incident_response(
    incident: Incident,
) -> IncidentResponse:
    """
    Convert a database Incident into an API response,
    including its classification evidence.
    """

    default_details = {
        "matched_keywords": [],
        "explanation": (
            "Classification details are unavailable for this incident."
        ),
        "scores": [],
        "tied_categories": [],
    }

    stored_details = incident.classification_details or {}

    classification_details = {
        **default_details,
        **stored_details,
    }

    return IncidentResponse(
        id=incident.id,
        title=incident.title,
        description=incident.description,
        service=incident.service,
        severity=incident.severity,
        category=incident.category,
        classification_details=classification_details,
        status=incident.status,
        created_at=incident.created_at,
    )


def create_incident(
    incident_data: IncidentCreate,
) -> IncidentResponse:
    """
    Classify and persist a new incident in PostgreSQL.

    Generate its vector embedding after successfully saving it.
    Embedding failure does not prevent incident creation.
    """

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

        classification_details = {
            "matched_keywords": list(
                classification.matched_keywords
            ),
            "explanation": classification.explanation,
            "scores": [
                [category, score]
                for category, score in classification.scores
            ],
            "tied_categories": list(
                classification.tied_categories
            ),
        }

        with SessionLocal() as db:
            new_incident = Incident(
                title=incident_data.title,
                description=incident_data.description,
                service=incident_data.service,
                severity=incident_data.severity,
                category=classification.category,
                classification_details=classification_details,
            )

            # Save the incident first.
            db.add(new_incident)
            db.commit()
            db.refresh(new_incident)

            logger.info(
                "Incident created successfully: %s",
                new_incident.id,
            )

            # Generate and store its embedding.
            # This is a separate operation so an AI failure
            # cannot undo the successfully saved incident.
            try:
                generate_incident_embedding(
                    db=db,
                    incident=new_incident,
                )

                logger.info(
                    "Generated embedding for incident %s",
                    new_incident.id,
                )

            except Exception:
                logger.exception(
                    "Incident %s was saved, but embedding "
                    "generation failed.",
                    new_incident.id,
                )

            return _to_incident_response(new_incident)

    except SQLAlchemyError as exc:
        logger.exception("Database error while creating incident")

        raise IncidentPersistenceError(
            "Unable to create incident due to a database error."
        ) from exc


def get_incident(
    incident_id: UUID,
) -> IncidentResponse | None:
    """Retrieve an incident by its ID."""

    try:
        with SessionLocal() as db:
            statement = select(Incident).where(
                Incident.id == incident_id
            )

            result = db.execute(statement)
            incident = result.scalar_one_or_none()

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


def list_incidents(
    limit: int = 10,
    offset: int = 0,
) -> list[IncidentResponse]:
    """Retrieve incidents with pagination."""

    try:
        with SessionLocal() as db:
            statement = (
                select(Incident)
                .order_by(Incident.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            result = db.execute(statement)
            incidents = result.scalars().all()

            return [
                _to_incident_response(incident)
                for incident in incidents
            ]

    except SQLAlchemyError as exc:
        logger.exception("Database error while listing incidents")

        raise IncidentPersistenceError(
            "Unable to retrieve incidents due to a database error."
        ) from exc


def update_incident_status(
    incident_id: UUID,
    new_status: str,
) -> IncidentResponse | None:
    """
    Update an incident's status after validating
    the allowed lifecycle transition.
    """

    try:
        with SessionLocal() as db:
            statement = select(Incident).where(
                Incident.id == incident_id
            )

            result = db.execute(statement)
            incident = result.scalar_one_or_none()

            if incident is None:
                return None

            allowed_statuses = ALLOWED_STATUS_TRANSITIONS.get(
                incident.status,
                set(),
            )

            if new_status not in allowed_statuses:
                raise InvalidIncidentStatusTransition(
                    f"Cannot transition incident from "
                    f"'{incident.status}' to '{new_status}'."
                )

            incident.status = new_status

            db.commit()
            db.refresh(incident)

            return _to_incident_response(incident)

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while updating incident status %s",
            incident_id,
        )

        raise IncidentPersistenceError(
            "Unable to update incident status due to a database error."
        ) from exc
