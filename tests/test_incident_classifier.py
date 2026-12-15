
import pytest

from app.services.incident_classifier import classify_incident


@pytest.mark.parametrize(
    ("title", "description", "service", "expected_category"),
    [
        (
            "Database connection failure",
            "PostgreSQL connection timeout",
            "payment-service",
            "database",
        ),
        (
            "API unavailable",
            "HTTP 500 internal server error",
            "user-service",
            "application",
        ),
        (
            "DNS resolution failure",
            "Network connection refused",
            "api-gateway",
            "network",
        ),
        (
            "High CPU utilization",
            "Server overload detected",
            "monitoring-service",
            "infrastructure",
        ),
        (
            "Deployment failed",
            "Release failed during rollout",
            "order-service",
            "deployment",
        ),
        (
            "Authentication failed",
            "Invalid token received",
            "identity-service",
            "authentication",
        ),
        (
            "Unexpected issue",
            "Something unusual happened",
            "general-service",
            "unknown",
        ),
    ],
)
def test_incident_classification(
    title,
    description,
    service,
    expected_category,
):
    result = classify_incident(
        title=title,
        description=description,
        service=service,
    )

    assert result.category == expected_category


def test_classification_is_case_insensitive():
    result = classify_incident(
        title="DATABASE CONNECTION FAILURE",
        description="POSTGRESQL CONNECTION TIMEOUT",
        service="payment-service",
    )

    assert result.category == "database"


def test_classification_returns_matched_keywords():
    result = classify_incident(
        title="Database connection failure",
        description="PostgreSQL connection timeout",
        service="payment-service",
    )

    assert result.category == "database"
    assert "database connection" in result.matched_keywords
    assert "postgresql" in result.matched_keywords
    assert result.explanation


def test_unknown_classification_has_no_matched_keywords():
    result = classify_incident(
        title="Unexpected issue",
        description="Something unusual happened",
        service="general-service",
    )

    assert result.category == "unknown"
    assert result.matched_keywords == ()


def test_classification_returns_category_scores():
    result = classify_incident(
        title="PostgreSQL database connection failure",
        description="Database connection timeout",
        service="payment-service",
    )

    assert result.category == "database"
    assert result.scores
    assert result.scores[0] == ("database", 2)


def test_equal_top_scores_return_unknown():
    result = classify_incident(
        title="Database network issue",
        description="An unexpected problem occurred",
        service="general-service",
    )

    assert result.category == "unknown"
    assert result.tied_categories == (
        "database",
        "network",
    )
    assert result.scores == (
        ("database", 1),
        ("network", 1),
    )
    assert "ambiguous" in result.explanation.lower()
