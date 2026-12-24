
import json
import logging
import re
import time
from functools import wraps
from uuid import UUID

from app.agents.state import InvestigationState
from app.database import SessionLocal
from app.services.incident_service import (
    get_incident,
    IncidentPersistenceError,
)
from app.services.incident_retrieval import retrieve_similar_incidents
from app.services.runbook_retrieval import retrieve_hybrid_runbooks
from app.services.llm_service import generate_llm_response
from app.services.gemini_service import (
    GeminiRateLimitError,
    GeminiRequestError,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


# --------------------------------------------------
# Unsupported technology guard
# --------------------------------------------------

KNOWN_TECHNOLOGIES = [
    "PostgreSQL",
    "Postgres",
    "MySQL",
    "MariaDB",
    "MongoDB",
    "Redis",
    "Elasticsearch",
    "OpenSearch",
    "Kafka",
    "RabbitMQ",
    "Cassandra",
    "DynamoDB",
    "SQLite",
    "Oracle",
    "SQL Server",
    "Memcached",
    "Nginx",
    "Apache",
    "FastAPI",
    "Django",
    "Flask",
    "Node.js",
    "React",
    "Kubernetes",
    "Docker",
    "AWS",
    "Azure",
    "GCP",
    "Google Cloud",
    "S3",
    "EC2",
    "Terraform",
    "Prometheus",
    "Grafana",
]


def remove_unsupported_technologies(
    text: str,
    current_incident_text: str,
) -> str | None:
    """
    Reject model-generated statements mentioning technologies
    absent from the current incident and explicitly supplied logs.
    """

    for technology in KNOWN_TECHNOLOGIES:
        pattern = re.compile(
            rf"(?<![A-Za-z0-9]){re.escape(technology)}(?![A-Za-z0-9])",
            re.IGNORECASE,
        )

        if pattern.search(text) and not pattern.search(
            current_incident_text
        ):
            logger.warning(
                "Rejected unsupported technology '%s' in AI output",
                technology,
            )
            return None

    return text


def filter_unsupported_items(
    items: list[str],
    current_incident_text: str,
) -> list[str]:
    """Keep only statements grounded in current incident context."""

    filtered = []

    for item in items:
        safe_item = remove_unsupported_technologies(
            item,
            current_incident_text,
        )

        if safe_item is not None:
            filtered.append(safe_item)

    return filtered


# --------------------------------------------------
# Node execution timing
# --------------------------------------------------

def timed_node(node_name: str):
    """Log start, completion and execution time for a graph node."""

    def decorator(func):

        @wraps(func)
        def wrapper(state):
            started_at = time.perf_counter()

            logger.info(
                "[INVESTIGATION] START %s",
                node_name,
            )

            try:
                return func(state)

            except Exception:
                logger.exception(
                    "[INVESTIGATION] ERROR %s",
                    node_name,
                )
                raise

            finally:
                elapsed = time.perf_counter() - started_at

                logger.info(
                    "[INVESTIGATION] FINISH %s elapsed=%.2fs",
                    node_name,
                    elapsed,
                )

        return wrapper

    return decorator


# --------------------------------------------------
# 1. Load incident
# --------------------------------------------------

@timed_node("load_incident")
def load_incident(state: InvestigationState) -> dict:
    """Retrieve incident details from PostgreSQL."""

    incident_id = state.get("incident_id")

    if not incident_id:
        return {
            "investigation_status": "failed",
            "errors": ["Incident ID is missing."],
        }

    try:
        incident = get_incident(UUID(incident_id))

        if incident is None:
            return {
                "investigation_status": "failed",
                "errors": [
                    f"Incident {incident_id} was not found."
                ],
            }

        logger.info("Loaded incident %s", incident_id)

        return {
            "title": incident.title,
            "description": incident.description,
            "service": incident.service,
            "severity": incident.severity,
            "category": incident.category,
            "status": incident.status,
            "investigation_status": "incident_loaded",
        }

    except (ValueError, IncidentPersistenceError):
        logger.exception(
            "Unable to load incident %s",
            incident_id,
        )

        return {
            "investigation_status": "failed",
            "errors": [
                f"Unable to load incident {incident_id}."
            ],
        }


# --------------------------------------------------
# 2. Retrieve similar incidents
# --------------------------------------------------

@timed_node("retrieve_similar_incidents")
def retrieve_similar_incidents_node(
    state: InvestigationState,
) -> dict:
    """Retrieve similar historical incidents using embeddings."""

    incident_id = state.get("incident_id")

    if not incident_id:
        return {
            "investigation_status": "similar_incidents_failed",
            "errors": ["Incident ID is missing."],
        }

    try:
        with SessionLocal() as db:
            similar_incidents = retrieve_similar_incidents(
                db=db,
                incident_id=UUID(incident_id),
                limit=5,
            )

        for incident in similar_incidents:
            incident["incident_id"] = str(
                incident["incident_id"]
            )

        logger.info(
            "Retrieved %d similar incidents for %s",
            len(similar_incidents),
            incident_id,
        )

        return {
            "similar_incidents": similar_incidents,
            "investigation_status": "similar_incidents_retrieved",
        }

    except Exception:
        logger.exception(
            "Similar incident retrieval failed for %s",
            incident_id,
        )

        return {
            "investigation_status": "similar_incidents_failed",
            "errors": [
                f"Similar incident retrieval failed for {incident_id}."
            ],
        }


# --------------------------------------------------
# 3. Retrieve runbook context
# --------------------------------------------------

@timed_node("retrieve_runbook_context")
def retrieve_runbook_context_node(
    state: InvestigationState,
) -> dict:
    """Retrieve troubleshooting instructions using hybrid search."""

    title = state.get("title", "")
    description = state.get("description", "")
    service = state.get("service", "")
    category = state.get("category", "")

    query_parts = [
        title,
        description,
        f"Service: {service}" if service else "",
        f"Category: {category}" if category else "",
    ]

    query = " ".join(
        part.strip()
        for part in query_parts
        if part and part.strip()
    )

    if not query:
        return {
            "investigation_status": "runbook_retrieval_failed",
            "errors": [
                "No incident context available for runbook search."
            ],
        }

    try:
        with SessionLocal() as db:
            runbook_chunks = retrieve_hybrid_runbooks(
                db=db,
                query=query,
                limit=5,
                semantic_weight=0.7,
                keyword_weight=0.3,
            )

        runbook_context = [
            {
                "id": str(chunk.id),
                "title": chunk.title,
                "source": chunk.source,
                "section": chunk.section,
                "content": chunk.content,
                "metadata": chunk.metadata_json,
            }
            for chunk in runbook_chunks
        ]

        logger.info(
            "Retrieved %d runbook chunks for incident %s",
            len(runbook_context),
            state.get("incident_id", "unknown"),
        )

        return {
            "runbook_context": runbook_context,
            "investigation_status": "runbook_context_retrieved",
        }

    except Exception:
        logger.exception(
            "Runbook retrieval failed for incident %s",
            state.get("incident_id", "unknown"),
        )

        return {
            "investigation_status": "runbook_retrieval_failed",
            "errors": [
                "Unable to retrieve relevant runbook context."
            ],
        }


# --------------------------------------------------
# 4. Analyze root cause using Ollama with Gemini fallback
# --------------------------------------------------

@timed_node("analyze_root_cause")
def analyze_root_cause_node(
    state: InvestigationState,
) -> dict:
    """
    Analyze incident context using Ollama first and Gemini as fallback.

    Model-generated explanations remain hypotheses.
    Evidence is assembled from incident records and
    explicitly supplied logs.
    """

    incident_context = {
        "incident_id": state.get("incident_id"),
        "title": state.get("title"),
        "description": state.get("description"),
        "service": state.get("service"),
        "severity": state.get("severity"),
        "category": state.get("category"),
    }

    similar_incidents = state.get("similar_incidents", [])
    runbook_context = state.get("runbook_context", [])
    supplied_logs = state.get("logs", [])

    if not incident_context.get("description"):
        return {
            "investigation_status": "root_cause_analysis_failed",
            "errors": ["Incident description is missing."],
        }

    # Only current incident details and supplied logs
    # determine which technologies are permitted.
    current_incident_text = (
        json.dumps(incident_context, default=str)
        + " "
        + json.dumps(supplied_logs, default=str)
    )

    prompt = f"""
You are an experienced Site Reliability Engineer
assisting with incident investigation.

Analyze the incident using ONLY the supplied information.

IMPORTANT RULES:

1. Never invent logs, metrics, events or facts.
2. Similar incidents are historical context, not proof
   that the same failure occurred in this incident.
3. Runbooks are diagnostic guidance, not proof of failure.
4. Only incident details and explicitly supplied logs are
   observed evidence.
5. Put possible explanations in hypotheses, never evidence.
6. If causal evidence is insufficient, say so in root_cause.
7. Recommendations must require human review.
8. Never claim that remediation has been executed.
9. Similarity scores are not probabilities.
10. Do not introduce services, technologies or failures
    unsupported by the current incident.
11. Hypotheses and recommendations must mention only
    technologies explicitly named in the current incident
    or its explicitly supplied logs.
12. Do not introduce technologies from historical incidents
    or retrieved runbooks into incident-specific findings.
13. When evidence is insufficient, request additional logs
    or metrics instead of inventing explanations.
14. Keep recommendations focused on the affected service.

INCIDENT:

{json.dumps(incident_context, indent=2, default=str)}

EXPLICITLY SUPPLIED LOGS:

{json.dumps(supplied_logs, indent=2, default=str)}

SIMILAR HISTORICAL INCIDENTS
(Context only; not proof of current failures):

{json.dumps(similar_incidents, indent=2, default=str)}

RETRIEVED RUNBOOK CONTEXT
(General guidance only; not proof of current failures):

{json.dumps(runbook_context, indent=2, default=str)}

Return ONLY valid JSON using this exact structure:

{{
    "root_cause": "Most likely explanation or insufficient evidence",
    "confidence": 0.0,
    "hypotheses": [
        "Possible explanation 1"
    ],
    "evidence": [
        "Evidence supported by supplied information"
    ],
    "missing_evidence": [
        "Information needed to confirm root cause"
    ],
    "recommended_actions": [
        "Diagnostic or corrective action requiring human review"
    ]
}}

Confidence must be a number between 0 and 1.
It is an estimate, not a statistically calibrated probability.
"""

    try:
        # generate_llm_response tries Ollama first.
        # If Ollama fails, it automatically tries Gemini.
        llm_started_at = time.perf_counter()

        logger.info(
            "[INVESTIGATION] START AI provider chain incident=%s",
            state.get("incident_id"),
        )

        try:
            response_text = generate_llm_response(prompt)

        finally:
            logger.info(
                "[INVESTIGATION] FINISH AI provider chain elapsed=%.2fs",
                time.perf_counter() - llm_started_at,
            )

        cleaned_response = response_text.strip()

        # Remove Markdown code fences if returned by the model.
        if cleaned_response.startswith("```"):
            cleaned_response = cleaned_response.split(
                "\n", 1
            )[1]

            if cleaned_response.rstrip().endswith("```"):
                cleaned_response = cleaned_response.rstrip()[:-3]

        analysis = json.loads(cleaned_response)

        required_fields = {
            "root_cause",
            "confidence",
            "hypotheses",
            "evidence",
            "missing_evidence",
            "recommended_actions",
        }

        if not isinstance(analysis, dict):
            raise ValueError(
                "AI provider response must be a JSON object."
            )

        if not required_fields.issubset(analysis):
            raise ValueError(
                "AI provider response is missing required fields."
            )

        if not isinstance(analysis["root_cause"], str):
            raise ValueError("Root cause must be a string.")

        if not isinstance(analysis["confidence"], (int, float)):
            raise ValueError("Confidence must be numeric.")

        if isinstance(analysis["confidence"], bool):
            raise ValueError("Confidence cannot be a boolean.")

        if not 0 <= analysis["confidence"] <= 1:
            raise ValueError(
                "Confidence must be between 0 and 1."
            )

        list_fields = [
            "hypotheses",
            "evidence",
            "missing_evidence",
            "recommended_actions",
        ]

        for field in list_fields:
            if not isinstance(analysis[field], list):
                raise ValueError(f"{field} must be a list.")

            if not all(
                isinstance(item, str)
                for item in analysis[field]
            ):
                raise ValueError(
                    f"Every item in {field} must be a string."
                )

        # --------------------------------------------------
        # Deterministic output filtering
        # --------------------------------------------------

        safe_root_cause = remove_unsupported_technologies(
            analysis["root_cause"],
            current_incident_text,
        )

        root_cause_rejected = safe_root_cause is None

        if root_cause_rejected:
            safe_root_cause = (
                "Insufficient evidence to determine the exact "
                "root cause. The generated explanation mentioned "
                "a technology not identified in the incident."
            )

        safe_hypotheses = filter_unsupported_items(
            analysis["hypotheses"],
            current_incident_text,
        )

        safe_missing_evidence = filter_unsupported_items(
            analysis["missing_evidence"],
            current_incident_text,
        )

        safe_recommended_actions = filter_unsupported_items(
            analysis["recommended_actions"],
            current_incident_text,
        )

        # --------------------------------------------------
        # Build evidence from trusted incident sources only.
        # Never accept model-generated evidence as fact.
        # --------------------------------------------------

        verified_evidence = []

        if incident_context.get("title"):
            verified_evidence.append(
                f"Incident title: {incident_context['title']}"
            )

        if incident_context.get("description"):
            verified_evidence.append(
                f"Incident description: {incident_context['description']}"
            )

        if incident_context.get("service"):
            verified_evidence.append(
                f"Affected service: {incident_context['service']}"
            )

        if incident_context.get("severity"):
            verified_evidence.append(
                f"Incident severity: {incident_context['severity']}"
            )

        if incident_context.get("category"):
            verified_evidence.append(
                f"Incident category: {incident_context['category']}"
            )

        for log_entry in supplied_logs:
            if isinstance(log_entry, str) and log_entry.strip():
                verified_evidence.append(
                    f"Supplied log: {log_entry.strip()}"
                )

        investigation_status = (
            "insufficient_evidence"
            if root_cause_rejected
            else "root_cause_analysis_completed"
        )

        logger.info(
            "Root cause analysis finished for incident %s with status %s",
            state.get("incident_id"),
            investigation_status,
        )

        return {
            "root_cause": safe_root_cause,
            "confidence": float(analysis["confidence"]),
            "hypotheses": safe_hypotheses,
            "evidence": verified_evidence,
            "missing_evidence": safe_missing_evidence,
            "recommended_actions": safe_recommended_actions,
            "investigation_status": investigation_status,
        }

    except GeminiRateLimitError:
        logger.warning(
            "Both AI providers exhausted their rate limits for incident %s",
            state.get("incident_id"),
        )

        return {
            "investigation_status": "ai_provider_rate_limit_exceeded",
            "errors": [
                "Ollama and Gemini are unavailable due to rate limits."
            ],
        }

    except GeminiRequestError:
        logger.exception(
            "Both AI providers failed for incident %s",
            state.get("incident_id"),
        )

        return {
            "investigation_status": "ai_provider_request_failed",
            "errors": [
                "Both Ollama and Gemini failed. "
                "Check application logs for details."
            ],
        }

    except Exception:
        logger.exception(
            "Root cause analysis failed for incident %s",
            state.get("incident_id"),
        )

        return {
            "investigation_status": "root_cause_analysis_failed",
            "errors": [
                "AI root cause analysis failed. "
                "Check application logs for details."
            ],
        }
