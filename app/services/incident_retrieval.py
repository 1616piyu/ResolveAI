
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.incident_embedding import IncidentEmbedding
from app.services.runbook_ingestion import generate_embeddings


def retrieve_similar_incidents(
    db: Session,
    incident_id: UUID,
    limit: int = 5,
) -> list[dict]:
    """
    Find incidents similar to the supplied incident
    using cosine distance between embeddings.
    """

    if limit < 1 or limit > 20:
        raise ValueError("Limit must be between 1 and 20.")

    current_embedding = db.execute(
        select(IncidentEmbedding.embedding).where(
            IncidentEmbedding.incident_id == incident_id
        )
    ).scalar_one_or_none()

    if current_embedding is None:
        raise ValueError(
            "Incident embedding not found. Generate its embedding first."
        )

    distance = IncidentEmbedding.embedding.cosine_distance(
        current_embedding
    )

    statement = (
        select(
            Incident,
            distance.label("distance"),
        )
        .join(
            IncidentEmbedding,
            Incident.id == IncidentEmbedding.incident_id,
        )
        .where(Incident.id != incident_id)
        .order_by(distance)
        .limit(limit)
    )

    rows = db.execute(statement).all()

    results = []

    for incident, cosine_distance in rows:
        similarity = max(0.0, min(1.0, 1.0 - float(cosine_distance)))

        results.append({
            "incident_id": incident.id,
            "title": incident.title,
            "description": incident.description,
            "service": incident.service,
            "severity": incident.severity,
            "category": incident.category,
            "status": incident.status,
            "similarity_score": round(similarity, 4),
        })

    return results
