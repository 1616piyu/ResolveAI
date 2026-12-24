
import json
from unittest.mock import patch

from app.agents.nodes import analyze_root_cause_node
from app.services.gemini_service import (
    GeminiRateLimitError,
    GeminiRequestError,
)


# --------------------------------------------------
# Shared test data
# --------------------------------------------------

VALID_ANALYSIS = {
    "root_cause": "Redis server may be unreachable.",
    "confidence": 0.75,
    "hypotheses": [
        "Redis service may be stopped.",
        "Network connectivity may be failing.",
    ],
    "evidence": [
        "Application cannot connect to Redis.",
    ],
    "missing_evidence": [
        "Redis server logs.",
    ],
    "recommended_actions": [
        "Human review required: Check Redis health.",
    ],
}

VALID_STATE = {
    "incident_id": "test-incident-123",
    "title": "Redis Connection Failure",
    "description": "Application cannot connect to Redis.",
    "service": "cache-service",
    "severity": "high",
    "similar_incidents": [
        {"title": "Previous Redis timeout"},
    ],
    "runbook_context": [
        {"title": "Redis Troubleshooting"},
    ],
}


# --------------------------------------------------
# 1. Successful analysis
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_successful_root_cause_analysis(mock_llm):
    mock_llm.return_value = json.dumps(VALID_ANALYSIS)

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "root_cause_analysis_completed"
    )
    assert result["root_cause"] == VALID_ANALYSIS["root_cause"]
    assert result["confidence"] == 0.75
    assert len(result["hypotheses"]) == 2
    assert not result.get("errors")

    mock_llm.assert_called_once()


# --------------------------------------------------
# 2. Missing incident description
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_missing_incident_description(mock_llm):
    state = {
        **VALID_STATE,
        "description": "",
    }

    result = analyze_root_cause_node(state)

    assert result["investigation_status"] == (
        "root_cause_analysis_failed"
    )
    assert "Incident description is missing." in result["errors"]

    mock_llm.assert_not_called()


# --------------------------------------------------
# 3. Analysis proceeds without retrieved context
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_analysis_without_supporting_context(mock_llm):
    mock_llm.return_value = json.dumps(VALID_ANALYSIS)

    state = {
        **VALID_STATE,
        "similar_incidents": [],
        "runbook_context": [],
    }

    result = analyze_root_cause_node(state)

    assert result["investigation_status"] == (
        "root_cause_analysis_completed"
    )
    assert result["root_cause"] == VALID_ANALYSIS["root_cause"]

    # Evidence must come from the current incident, not the model.
    assert any(
        "Redis" in item or "Application" in item
        for item in result["evidence"]
    )

    mock_llm.assert_called_once()


# --------------------------------------------------
# 4. Invalid JSON response
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_invalid_ollama_json(mock_llm):
    mock_llm.return_value = "This is not valid JSON"

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "root_cause_analysis_failed"
    )
    assert result["errors"]


# --------------------------------------------------
# 5. Missing required JSON fields
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_missing_required_fields(mock_llm):
    incomplete_analysis = {
        "root_cause": "Unknown",
        "confidence": 0.5,
    }

    mock_llm.return_value = json.dumps(incomplete_analysis)

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "root_cause_analysis_failed"
    )
    assert result["errors"]


# --------------------------------------------------
# 6. Confidence outside valid range
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_invalid_confidence(mock_llm):
    invalid_analysis = {
        **VALID_ANALYSIS,
        "confidence": 1.5,
    }

    mock_llm.return_value = json.dumps(invalid_analysis)

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "root_cause_analysis_failed"
    )
    assert result["errors"]


# --------------------------------------------------
# 7. Invalid list field
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_invalid_hypotheses_type(mock_llm):
    invalid_analysis = {
        **VALID_ANALYSIS,
        "hypotheses": "Redis may be unavailable",
    }

    mock_llm.return_value = json.dumps(invalid_analysis)

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "root_cause_analysis_failed"
    )
    assert result["errors"]


# --------------------------------------------------
# 8. Both AI providers fail with a request error
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_ollama_api_failure(mock_llm):
    mock_llm.side_effect = GeminiRequestError(
        "Both Ollama and Gemini providers failed."
    )

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "ai_provider_request_failed"
    )
    assert result["errors"]

    mock_llm.assert_called_once()


# --------------------------------------------------
# 9. AI provider rate limit handling
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_ollama_rate_limit_handling(mock_llm):
    mock_llm.side_effect = GeminiRateLimitError(
        "Both AI providers are unavailable due to rate limits."
    )

    result = analyze_root_cause_node(VALID_STATE)

    assert result["investigation_status"] == (
        "ai_provider_rate_limit_exceeded"
    )
    assert result["errors"]

    assert "rate limit" in result["errors"][0].lower()

    mock_llm.assert_called_once()


# --------------------------------------------------
# 10. Model-generated evidence must not be trusted
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_model_cannot_inject_unverified_evidence(mock_llm):
    fabricated_analysis = {
        **VALID_ANALYSIS,
        "root_cause": (
            "PostgreSQL connection pool exhaustion may be occurring."
        ),
        "confidence": 0.75,
        "hypotheses": [
            "PostgreSQL connection pool exhaustion during peak traffic.",
        ],
        "evidence": [
            "Redis server logs confirm Redis has crashed.",
            "Database metrics confirm PostgreSQL is unavailable.",
        ],
        "missing_evidence": [
            "PostgreSQL connection pool metrics.",
        ],
        "recommended_actions": [
            "Review PostgreSQL connection pooling.",
        ],
    }

    mock_llm.return_value = json.dumps(fabricated_analysis)

    state = {
        **VALID_STATE,
        "title": "Database connection failures",
        "description": (
            "Production API experiences PostgreSQL "
            "connection timeouts during peak traffic."
        ),
        "service": "api",
        "severity": "high",
        "category": "database",
        "logs": [],
    }

    result = analyze_root_cause_node(state)

    assert result["investigation_status"] == (
        "root_cause_analysis_completed"
    )

    assert (
        "Incident title: Database connection failures"
        in result["evidence"]
    )

    assert any(
        "PostgreSQL connection timeouts" in item
        for item in result["evidence"]
    )

    assert not any(
        "Redis" in item or "Database metrics" in item
        for item in result["evidence"]
    )


# --------------------------------------------------
# 11. Reject unsupported technologies in findings
# --------------------------------------------------

@patch("app.agents.nodes.generate_llm_response")
def test_unsupported_technologies_are_removed(mock_llm):
    fabricated_analysis = {
        **VALID_ANALYSIS,
        "root_cause": (
            "PostgreSQL connection pool exhaustion may be occurring."
        ),
        "confidence": 0.75,
        "hypotheses": [
            "PostgreSQL connection pool exhaustion during peak traffic.",
            "Redis cache connection timeout during transaction processing.",
        ],
        "evidence": [
            "Production API experiences PostgreSQL connection timeouts."
        ],
        "missing_evidence": [
            "PostgreSQL connection pool metrics."
        ],
        "recommended_actions": [
            "Review PostgreSQL connection pooling.",
            "Check Redis connection settings and network connectivity.",
        ],
    }

    mock_llm.return_value = json.dumps(fabricated_analysis)

    state = {
        **VALID_STATE,
        "title": "Database connection failures",
        "description": (
            "Production API experiences PostgreSQL "
            "connection timeouts during peak traffic."
        ),
        "service": "api",
        "severity": "high",
        "category": "database",
        "logs": [],
        "similar_incidents": [
            {"description": "Redis cache connection failures"}
        ],
        "runbook_context": [
            {"content": "Redis troubleshooting instructions"}
        ],
    }

    result = analyze_root_cause_node(state)

    assert result["investigation_status"] == (
        "root_cause_analysis_completed"
    )

    assert any(
        "PostgreSQL" in item
        for item in result["hypotheses"]
    )

    assert not any(
        "Redis" in item
        for item in result["hypotheses"]
    )

    assert not any(
        "Redis" in item
        for item in result["recommended_actions"]
    )
