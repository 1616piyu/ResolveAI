
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models.investigation import Investigation


logger = logging.getLogger(__name__)


class InvestigationPersistenceError(Exception):
    """Raised when an investigation database operation fails."""


def save_investigation(
    incident_id: UUID,
    investigation_data: dict,
) -> Investigation:
    """
    Persist an AI investigation result in PostgreSQL.

    Every execution creates a new record, preserving
    the history of previous investigations.
    """

    try:
        with SessionLocal() as db:
            investigation = Investigation(
                incident_id=incident_id,
                investigation_status=investigation_data.get(
                    "investigation_status",
                    "unknown",
                ),
                root_cause=investigation_data.get("root_cause"),
                confidence=investigation_data.get("confidence"),
                hypotheses=investigation_data.get("hypotheses", []),
                evidence=investigation_data.get("evidence", []),
                missing_evidence=investigation_data.get(
                    "missing_evidence",
                    [],
                ),
                recommended_actions=investigation_data.get(
                    "recommended_actions",
                    [],
                ),
                errors=investigation_data.get("errors", []),
            )

            db.add(investigation)
            db.commit()
            db.refresh(investigation)

            logger.info(
                "Investigation saved successfully: %s "
                "for incident %s",
                investigation.id,
                incident_id,
            )

            return investigation

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while saving investigation "
            "for incident %s",
            incident_id,
        )

        raise InvestigationPersistenceError(
            "Unable to save investigation due to a database error."
        ) from exc


def list_investigations(
    incident_id: UUID,
) -> list[Investigation]:
    """Retrieve investigation history for an incident."""

    try:
        with SessionLocal() as db:
            statement = (
                select(Investigation)
                .where(Investigation.incident_id == incident_id)
                .order_by(Investigation.created_at.desc())
            )

            result = db.execute(statement)

            return list(result.scalars().all())

    except SQLAlchemyError as exc:
        logger.exception(
            "Database error while retrieving investigation history "
            "for incident %s",
            incident_id,
        )

        raise InvestigationPersistenceError(
            "Unable to retrieve investigation history."
        ) from exc