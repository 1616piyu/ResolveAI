
import os

os.environ["DB_NAME"] = "resolveai_test"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import app.main as main_module


@pytest.fixture
def client():
    with TestClient(main_module.app) as test_client:
        yield test_client


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "resolveai",
    }


def test_readiness_check(client):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "service": "resolveai",
        "database": "connected",
    }


def test_readiness_check_database_unavailable(
    client,
    monkeypatch,
):
    def simulate_database_failure():
        raise SQLAlchemyError("Simulated database failure")

    monkeypatch.setattr(
        main_module.engine,
        "connect",
        simulate_database_failure,
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "not_ready",
        "service": "resolveai",
        "database": "unavailable",
    }
