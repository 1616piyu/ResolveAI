
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.incident_embedding import IncidentEmbedding
from app.services.runbook_ingestion import generate_embeddings


def build_incident_text(incident: Incident) -> str:
    """Build meaningful text from incident details."""

    parts = [
        f"Title: {incident.title}",
        f"Description: {incident.description}",
        f"Service: {incident.service}",
        f"Category: {incident.category}",
    ]

    return "\n".join(parts)


def generate_incident_embedding(
    db: Session,
    incident: Incident,
) -> IncidentEmbedding:
    """Generate and store an incident embedding."""

    incident_text = build_incident_text(incident)
    embeddings = generate_embeddings([incident_text])

    if not embeddings:
        raise ValueError("Unable to generate incident embedding.")

    embedding_vector = embeddings[0]

    try:
        existing_embedding = (
            db.query(IncidentEmbedding)
            .filter(
                IncidentEmbedding.incident_id == incident.id
            )
            .first()
        )

        if existing_embedding:
            existing_embedding.embedding = embedding_vector
            record = existing_embedding
        else:
            record = IncidentEmbedding(
                incident_id=incident.id,
                embedding=embedding_vector,
            )
            db.add(record)

        db.commit()
        db.refresh(record)

        return record

    except Exception:
        db.rollback()
        raise
