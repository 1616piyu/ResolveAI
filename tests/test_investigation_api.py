
import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

os.environ["DB_NAME"] = "resolveai_test"

from app.database import Base, engine
from app.main import app
from app.models.incident import Incident
from app.models.investigation import Investigation
from app.services.investigation_service import (
    InvestigationPersistenceError,
)
import app.routes.incidents as incident_routes


@pytest.fixture(scope="session", autouse=True)
def prepare_test_database():
    """Prepare the dedicated test database."""

    if engine.url.database != "resolveai_test":
        raise RuntimeError(
            f"Unsafe database selected: {engine.url.database}"
        )

    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def clean_test_data():
    """Remove investigation and incident test records."""

    with engine.begin() as connection:
        connection.execute(delete(Investigation))
        connection.execute(delete(Incident))

    yield

    with engine.begin() as connection:
        connection.execute(delete(Investigation))
        connection.execute(delete(Incident))


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI test client."""

    with TestClient(app) as test_client:
        yield test_client


def create_test_incident(client):
    """Create an incident through the API."""

    response = client.post(
        "/incidents",
        json={
            "title": "Payment Database Timeout",
            "description": (
                "Payment API is experiencing PostgreSQL "
                "connection timeout errors."
            ),
            "service": "payment-service",
            "severity": "high",
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def sample_investigation_result():
    """Return a predictable mocked AI investigation result."""

    return {
        "investigation_status": "root_cause_analysis_completed",
        "root_cause": "Database connection pool exhaustion.",
        "confidence": 0.85,
        "hypotheses": [
            "Connection pool exhausted.",
            "Database server overloaded.",
        ],
        "evidence": [
            "Application logs show connection timeouts."
        ],
        "missing_evidence": [
            "Database connection pool metrics."
        ],
        "recommended_actions": [
            "Inspect database connection pool configuration."
        ],
        "errors": [],
    }


# --------------------------------------------------
# Successful investigation API tests
# --------------------------------------------------

def test_investigation_is_saved(client, monkeypatch):
    """Verify that an AI investigation is persisted."""

    incident_id = create_test_incident(client)

    result = sample_investigation_result()

    monkeypatch.setattr(
        incident_routes.investigation_graph,
        "invoke",
        lambda state: result,
    )

    response = client.post(
        f"/incidents/{incident_id}/investigate"
    )

    assert response.status_code == 200
    assert response.json()["incident_id"] == incident_id
    assert response.json()["root_cause"] == result["root_cause"]

    history_response = client.get(
        f"/incidents/{incident_id}/investigations"
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert len(history) == 1
    assert history[0]["incident_id"] == incident_id
    assert history[0]["root_cause"] == result["root_cause"]
    assert history[0]["confidence"] == 0.85
    assert history[0]["id"] is not None
    assert history[0]["created_at"] is not None


def test_multiple_investigations_are_preserved(
    client,
    monkeypatch,
):
    """Verify that repeated investigations create separate records."""

    incident_id = create_test_incident(client)

    first_result = sample_investigation_result()

    monkeypatch.setattr(
        incident_routes.investigation_graph,
        "invoke",
        lambda state: first_result,
    )

    first_response = client.post(
        f"/incidents/{incident_id}/investigate"
    )

    assert first_response.status_code == 200

    second_result = sample_investigation_result()
    second_result["root_cause"] = (
        "Database connection pool misconfiguration."
    )

    monkeypatch.setattr(
        incident_routes.investigation_graph,
        "invoke",
        lambda state: second_result,
    )

    second_response = client.post(
        f"/incidents/{incident_id}/investigate"
    )

    assert second_response.status_code == 200

    history_response = client.get(
        f"/incidents/{incident_id}/investigations"
    )

    history = history_response.json()

    assert history_response.status_code == 200
    assert len(history) == 2

    assert history[0]["root_cause"] == second_result["root_cause"]
    assert history[1]["root_cause"] == first_result["root_cause"]

    assert history[0]["id"] != history[1]["id"]


# --------------------------------------------------
# Missing incident tests
# --------------------------------------------------

def test_investigate_nonexistent_incident(client):
    """Investigation should return 404 for an unknown incident."""

    from uuid import uuid4

    response = client.post(
        f"/incidents/{uuid4()}/investigate"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Incident not found."


def test_get_history_for_nonexistent_incident(client):
    """History retrieval should return 404 for an unknown incident."""

    from uuid import uuid4

    response = client.get(
        f"/incidents/{uuid4()}/investigations"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Incident not found."


# --------------------------------------------------
# Persistence error tests
# --------------------------------------------------

def test_investigation_persistence_error(
    client,
    monkeypatch,
):
    """Verify safe handling when investigation saving fails."""

    incident_id = create_test_incident(client)

    monkeypatch.setattr(
        incident_routes.investigation_graph,
        "invoke",
        lambda state: sample_investigation_result(),
    )

    def raise_persistence_error(*args, **kwargs):
        raise InvestigationPersistenceError(
            "Simulated persistence failure"
        )

    monkeypatch.setattr(
        incident_routes,
        "save_investigation",
        raise_persistence_error,
    )

    response = client.post(
        f"/incidents/{incident_id}/investigate"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Investigation completed, but its result could not be saved."
    )


def test_history_persistence_error(
    client,
    monkeypatch,
):
    """Verify safe handling when history retrieval fails."""

    incident_id = create_test_incident(client)

    def raise_persistence_error(*args, **kwargs):
        raise InvestigationPersistenceError(
            "Simulated history retrieval failure"
        )

    monkeypatch.setattr(
        incident_routes,
        "list_investigations",
        raise_persistence_error,
    )

    response = client.get(
        f"/incidents/{incident_id}/investigations"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to retrieve investigation history."
    )


# --------------------------------------------------
# Ollama rate-limit API test
# --------------------------------------------------

def test_ollama_rate_limit_is_saved_in_history(
    client,
    monkeypatch,
):
    """Verify Ollama rate-limit failures are returned and persisted."""

    incident_id = create_test_incident(client)

    rate_limit_result = {
        "investigation_status": "ollama_rate_limit_exceeded",
        "root_cause": None,
        "confidence": None,
        "hypotheses": [],
        "evidence": [],
        "missing_evidence": [],
        "recommended_actions": [],
        "errors": [
            "Ollama rate limit exceeded. Please retry later."
        ],
    }

    monkeypatch.setattr(
        incident_routes.investigation_graph,
        "invoke",
        lambda state: rate_limit_result,
    )

    response = client.post(
        f"/incidents/{incident_id}/investigate"
    )

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["investigation_status"] == (
        "ollama_rate_limit_exceeded"
    )
    assert response_data["root_cause"] is None
    assert response_data["confidence"] is None
    assert response_data["errors"] == rate_limit_result["errors"]

    # Verify the failure was persisted.
    history_response = client.get(
        f"/incidents/{incident_id}/investigations"
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert len(history) == 1
    assert history[0]["investigation_status"] == (
        "ollama_rate_limit_exceeded"
    )
    assert history[0]["root_cause"] is None
    assert history[0]["confidence"] is None
    assert history[0]["errors"] == rate_limit_result["errors"]
