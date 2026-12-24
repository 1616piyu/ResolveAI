
import os
from uuid import uuid4

import pytest
from sqlalchemy import delete

os.environ["DB_NAME"] = "resolveai_test"

from app.database import Base, SessionLocal, engine
from app.models.incident import Incident
from app.models.investigation import Investigation
from app.services.investigation_service import (
    list_investigations,
    save_investigation,
)


@pytest.fixture(scope="session", autouse=True)
def prepare_test_database():
    """Prepare the dedicated test database."""

    if engine.url.database != "resolveai_test":
        raise RuntimeError(
            f"Unsafe database selected: {engine.url.database}"
        )

    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def incident_id():
    """Create an incident for investigation persistence tests."""

    test_incident_id = uuid4()

    with SessionLocal() as db:
        incident = Incident(
            id=test_incident_id,
            title="Test Database Incident",
            description="PostgreSQL connection timeout.",
            service="payment-service",
            severity="high",
            category="database",
            classification_details={},
            status="received",
        )

        db.add(incident)
        db.commit()

    yield test_incident_id

    with engine.begin() as connection:
        connection.execute(
            delete(Investigation).where(
                Investigation.incident_id == test_incident_id
            )
        )
        connection.execute(
            delete(Incident).where(
                Incident.id == test_incident_id
            )
        )


def sample_investigation_data():
    return {
        "investigation_status": "root_cause_analysis_completed",
        "root_cause": "Redis connection timeout.",
        "confidence": 0.85,
        "hypotheses": [
            "Redis service unavailable.",
            "Connection pool exhausted.",
        ],
        "evidence": [
            "Application logs show connection timeouts."
        ],
        "missing_evidence": [
            "Redis server health metrics."
        ],
        "recommended_actions": [
            "Verify Redis service health."
        ],
        "errors": [],
    }


def test_save_investigation(incident_id):
    """Verify an investigation is persisted in PostgreSQL."""

    data = sample_investigation_data()

    saved = save_investigation(
        incident_id=incident_id,
        investigation_data=data,
    )

    assert saved.id is not None
    assert saved.incident_id == incident_id
    assert saved.investigation_status == data["investigation_status"]
    assert saved.root_cause == data["root_cause"]
    assert saved.confidence == data["confidence"]
    assert saved.hypotheses == data["hypotheses"]
    assert saved.evidence == data["evidence"]
    assert saved.missing_evidence == data["missing_evidence"]
    assert saved.recommended_actions == data["recommended_actions"]
    assert saved.errors == data["errors"]
    assert saved.created_at is not None


def test_list_investigation_history(incident_id):
    """Verify multiple investigations are retained as history."""

    first = save_investigation(
        incident_id,
        sample_investigation_data(),
    )

    second_data = sample_investigation_data()
    second_data["root_cause"] = "Connection pool misconfiguration."

    second = save_investigation(
        incident_id,
        second_data,
    )

    history = list_investigations(incident_id)

    assert len(history) == 2

    history_ids = {item.id for item in history}

    assert first.id in history_ids
    assert second.id in history_ids

    assert history[0].created_at >= history[1].created_at


def test_list_investigations_for_unknown_incident():
    """An incident without investigation history returns an empty list."""

    history = list_investigations(uuid4())

    assert history == []