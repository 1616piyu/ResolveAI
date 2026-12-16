
import os
from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

os.environ["DB_NAME"] = "resolveai_test"

from app.database import Base, engine
from app.main import app
from app.models.incident import Incident
from app.services.incident_service import IncidentPersistenceError
import app.routes.incidents as incident_routes


@pytest.fixture(scope="session", autouse=True)
def prepare_test_database():
    """Create tables in the dedicated test database."""

    if engine.url.database != "resolveai_test":
        raise RuntimeError(
            f"Unsafe database selected: {engine.url.database}"
        )

    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def clean_incidents():
    """Clean incident records before and after each test."""

    with engine.begin() as connection:
        connection.execute(delete(Incident))

    yield

    with engine.begin() as connection:
        connection.execute(delete(Incident))


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI test client."""

    with TestClient(app) as test_client:
        yield test_client


def valid_incident_payload():
    return {
        "title": "Payment Service Timeout",
        "description": (
            "Payment API is experiencing timeout errors "
            "during checkout transactions."
        ),
        "service": "payment-service",
        "severity": "high",
    }


def raise_database_error(*args, **kwargs):
    """Simulate a database persistence failure."""

    raise IncidentPersistenceError("Simulated database failure")


# --------------------------------------------------
# Normal API tests
# --------------------------------------------------

def test_create_incident(client: TestClient):
    payload = valid_incident_payload()

    response = client.post("/incidents", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == payload["title"]
    assert data["description"] == payload["description"]
    assert data["service"] == payload["service"]
    assert data["severity"] == payload["severity"]
    assert data["category"] == "unknown"
    assert data["status"] == "received"
    assert "id" in data
    assert "created_at" in data


def test_create_incident_with_automatic_classification(
    client: TestClient,
):
    """Verify the API automatically classifies database incidents."""

    payload = {
        "title": "Database connection failure",
        "description": (
            "PostgreSQL connection timeout detected "
            "during payment processing."
        ),
        "service": "payment-service",
        "severity": "high",
    }

    response = client.post("/incidents", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert data["category"] == "database"
    assert data["status"] == "received"


def test_incident_category_persists_after_retrieval(
    client: TestClient,
):
    """Verify the classified category is persisted in PostgreSQL."""

    payload = {
        "title": "Authentication failed",
        "description": (
            "Invalid token received while accessing the API."
        ),
        "service": "identity-service",
        "severity": "critical",
    }

    created = client.post("/incidents", json=payload)

    assert created.status_code == 201

    incident_id = created.json()["id"]

    retrieved = client.get(f"/incidents/{incident_id}")

    assert retrieved.status_code == 200
    assert retrieved.json()["category"] == "authentication"
    assert retrieved.json()["id"] == incident_id


def test_classification_details_persist_after_retrieval(
    client: TestClient,
):
    """
    Verify all classification evidence survives
    PostgreSQL persistence and API retrieval.
    """

    payload = {
        "title": "Database connection failure",
        "description": (
            "PostgreSQL connection timeout detected "
            "during payment processing."
        ),
        "service": "payment-service",
        "severity": "high",
    }

    created = client.post("/incidents", json=payload)

    assert created.status_code == 201

    created_data = created.json()
    incident_id = created_data["id"]

    created_details = created_data["classification_details"]

    assert created_data["category"] == "database"
    assert created_details["matched_keywords"]
    assert created_details["explanation"]
    assert created_details["scores"]
    assert isinstance(created_details["tied_categories"], list)

    retrieved = client.get(f"/incidents/{incident_id}")

    assert retrieved.status_code == 200

    retrieved_data = retrieved.json()
    retrieved_details = retrieved_data["classification_details"]

    assert retrieved_data["id"] == incident_id
    assert retrieved_data["category"] == "database"

    assert (
        retrieved_details["matched_keywords"]
        == created_details["matched_keywords"]
    )

    assert (
        retrieved_details["explanation"]
        == created_details["explanation"]
    )

    assert (
        retrieved_details["scores"]
        == created_details["scores"]
    )

    assert (
        retrieved_details["tied_categories"]
        == created_details["tied_categories"]
    )


def test_incident_without_matching_keywords_is_unknown(
    client: TestClient,
):
    """Incidents without matching evidence should be unknown."""

    payload = {
        "title": "Unexpected operational issue",
        "description": (
            "An unusual event occurred during normal operations."
        ),
        "service": "general-service",
        "severity": "medium",
    }

    response = client.post("/incidents", json=payload)

    assert response.status_code == 201
    assert response.json()["category"] == "unknown"


def test_get_existing_incident(client: TestClient):
    payload = valid_incident_payload()

    created = client.post("/incidents", json=payload)

    assert created.status_code == 201

    incident_id = created.json()["id"]

    response = client.get(f"/incidents/{incident_id}")

    assert response.status_code == 200
    assert response.json()["id"] == incident_id
    assert response.json()["title"] == payload["title"]


def test_list_incidents_with_pagination(client: TestClient):
    for number in range(3):
        payload = {
            "title": f"Test Incident Number {number}",
            "description": (
                f"This is a test incident description number {number}."
            ),
            "service": "test-service",
            "severity": "medium",
        }

        response = client.post("/incidents", json=payload)
        assert response.status_code == 201

    first_page = client.get("/incidents?limit=2&offset=0")
    second_page = client.get("/incidents?limit=2&offset=1")

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_data = first_page.json()
    second_data = second_page.json()

    assert len(first_data) == 2
    assert len(second_data) == 2

    first_ids = {item["id"] for item in first_data}
    second_ids = {item["id"] for item in second_data}

    assert len(first_ids & second_ids) == 1


def test_create_incident_with_invalid_data(client: TestClient):
    payload = valid_incident_payload()
    payload["severity"] = "extreme"

    response = client.post("/incidents", json=payload)

    assert response.status_code == 422


def test_get_nonexistent_incident(client: TestClient):
    nonexistent_id = str(uuid4())

    response = client.get(f"/incidents/{nonexistent_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Incident not found"


# --------------------------------------------------
# Incident lifecycle tests
# --------------------------------------------------

def test_update_incident_status(client: TestClient):
    """Verify a valid incident status update."""

    created = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    incident_id = created.json()["id"]

    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "investigating"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == incident_id
    assert response.json()["status"] == "investigating"


def test_complete_incident_lifecycle(client: TestClient):
    """Verify an incident can progress through every lifecycle stage."""

    created = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    assert created.status_code == 201

    incident_id = created.json()["id"]

    lifecycle = [
        "investigating",
        "identified",
        "mitigating",
        "resolved",
    ]

    for next_status in lifecycle:
        response = client.patch(
            f"/incidents/{incident_id}/status",
            json={"status": next_status},
        )

        assert response.status_code == 200
        assert response.json()["status"] == next_status

    final_response = client.get(
        f"/incidents/{incident_id}"
    )

    assert final_response.status_code == 200
    assert final_response.json()["status"] == "resolved"


def test_invalid_incident_status_transition(client: TestClient):
    """An incident cannot move directly from received to resolved."""

    created = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    incident_id = created.json()["id"]

    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "resolved"},
    )

    assert response.status_code == 409

    current = client.get(f"/incidents/{incident_id}")

    assert current.status_code == 200
    assert current.json()["status"] == "received"


def test_update_nonexistent_incident_status(client: TestClient):
    """Updating a nonexistent incident should return 404."""

    nonexistent_id = str(uuid4())

    response = client.patch(
        f"/incidents/{nonexistent_id}/status",
        json={"status": "investigating"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Incident not found"


def test_update_incident_with_invalid_status(client: TestClient):
    """Unsupported status values should fail Pydantic validation."""

    created = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    incident_id = created.json()["id"]

    response = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "blocked"},
    )

    assert response.status_code == 422


def test_update_incident_status_after_resolution(client: TestClient):
    """A resolved incident cannot transition to another status."""

    created = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    incident_id = created.json()["id"]

    for next_status in [
        "investigating",
        "identified",
        "mitigating",
        "resolved",
    ]:
        response = client.patch(
            f"/incidents/{incident_id}/status",
            json={"status": next_status},
        )
        assert response.status_code == 200

    rejected = client.patch(
        f"/incidents/{incident_id}/status",
        json={"status": "investigating"},
    )

    assert rejected.status_code == 409

    current = client.get(f"/incidents/{incident_id}")

    assert current.json()["status"] == "resolved"


# --------------------------------------------------
# Database error handling tests
# --------------------------------------------------

def test_create_incident_database_error(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(
        incident_routes,
        "create_incident",
        raise_database_error,
    )

    response = client.post(
        "/incidents",
        json=valid_incident_payload(),
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to create incident. Please try again later."
    )


def test_list_incidents_database_error(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(
        incident_routes,
        "list_incidents",
        raise_database_error,
    )

    response = client.get("/incidents")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to retrieve incidents. Please try again later."
    )


def test_get_incident_database_error(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(
        incident_routes,
        "get_incident",
        raise_database_error,
    )

    response = client.get(f"/incidents/{uuid4()}")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to retrieve incident. Please try again later."
    )


def test_update_incident_status_database_error(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(
        incident_routes,
        "update_incident_status",
        raise_database_error,
    )

    response = client.patch(
        f"/incidents/{uuid4()}/status",
        json={"status": "investigating"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to update incident status. Please try again later."
    )
