
import os
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

os.environ["DB_NAME"] = "resolveai_test"

import app.services.incident_service as incident_service
from app.schemas.incident import IncidentCreate
from app.services.incident_service import IncidentPersistenceError


class FailingSession:
    """Simulate a database session that fails."""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def add(self, instance):
        pass

    def commit(self):
        raise SQLAlchemyError("Simulated database failure")
    def execute(self, statement):
        raise SQLAlchemyError("Simulated database failure")
    def get(self, model, record_id):
        raise SQLAlchemyError("Simulated database failure")

    def scalars(self, statement):
        raise SQLAlchemyError("Simulated database failure")


@pytest.fixture
def failing_database(monkeypatch):
    """Replace SessionLocal with a failing database session."""

    monkeypatch.setattr(
        incident_service,
        "SessionLocal",
        lambda: FailingSession(),
    )


def test_create_incident_database_failure(failing_database):
    incident_data = IncidentCreate(
        title="Payment Service Failure",
        description=(
            "Payment service is experiencing database errors."
        ),
        service="payment-service",
        severity="high",
    )

    with pytest.raises(IncidentPersistenceError):
        incident_service.create_incident(incident_data)


def test_get_incident_database_failure(failing_database):
    incident_id = uuid4()

    with pytest.raises(IncidentPersistenceError):
        incident_service.get_incident(incident_id)


def test_list_incidents_database_failure(failing_database):
    with pytest.raises(IncidentPersistenceError):
        incident_service.list_incidents()
