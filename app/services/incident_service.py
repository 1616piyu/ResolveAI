
from uuid import UUID
from sqlalchemy import select

from app.database import SessionLocal
from app.models.incident import Incident
from app.schemas.incident import IncidentCreate, IncidentResponse


def create_incident(
    incident_data: IncidentCreate,
) -> IncidentResponse:
    """Create and persist a new incident in PostgreSQL."""

    # Open a database session
    with SessionLocal() as db:
        # Convert validated API data into a database model
        new_incident = Incident(
            title=incident_data.title,
            description=incident_data.description,
            service=incident_data.service,
            severity=incident_data.severity,
        )

        # Add the incident to the database session
        db.add(new_incident)

        # Save the transaction to PostgreSQL
        db.commit()

        # Retrieve generated values such as UUID and created_at
        db.refresh(new_incident)

        # Convert database model to API response schema
        response = IncidentResponse(
            id=new_incident.id,
            title=new_incident.title,
            description=new_incident.description,
            service=new_incident.service,
            severity=new_incident.severity,
            status=new_incident.status,
            created_at=new_incident.created_at,
        )

        return response


def get_incident(
    incident_id: UUID,
) -> IncidentResponse | None:
    """Retrieve an incident from PostgreSQL by its UUID."""

    with SessionLocal() as db:
        incident = db.get(Incident, incident_id)

        if incident is None:
            return None

        return IncidentResponse(
            id=incident.id,
            title=incident.title,
            description=incident.description,
            service=incident.service,
            severity=incident.severity,
            status=incident.status,
            created_at=incident.created_at,
        )


def list_incidents(
    limit: int = 10,
    offset: int = 0,
) -> list[IncidentResponse]:
    with SessionLocal() as db:
        statement = (
            select(Incident)
            .order_by(Incident.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        incidents = db.scalars(statement).all()

        return [
            IncidentResponse(
                id=incident.id,
                title=incident.title,
                description=incident.description,
                service=incident.service,
                severity=incident.severity,
                status=incident.status,
                created_at=incident.created_at,
            )
            for incident in incidents
        ]
