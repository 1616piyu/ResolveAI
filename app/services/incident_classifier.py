
from dataclasses import dataclass


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    matched_keywords: tuple[str, ...]
    explanation: str


CLASSIFICATION_RULES = {
    "authentication": (
        "authentication failed",
        "unauthorized",
        "invalid token",
        "login failure",
        "login failed",
        "access denied",
        "permission denied",
        "forbidden",
    ),
    "database": (
        "database",
        "postgresql",
        "postgres",
        "mysql",
        "mongodb",
        "sql query",
        "connection pool",
        "deadlock",
        "database timeout",
    ),
    "network": (
        "dns",
        "dns failure",
        "network",
        "connection refused",
        "connection reset",
        "packet loss",
        "gateway timeout",
        "network timeout",
    ),
    "deployment": (
        "deployment failed",
        "deployment failure",
        "rollback",
        "release failed",
        "build failed",
        "container image",
        "version mismatch",
    ),
    "infrastructure": (
        "high cpu",
        "cpu utilization",
        "high memory",
        "memory exhaustion",
        "disk full",
        "disk space",
        "server overload",
        "resource exhaustion",
    ),
    "application": (
        "application crash",
        "application error",
        "http 500",
        "internal server error",
        "unhandled exception",
        "api error",
        "application timeout",
        "service crash",
    ),
}


def classify_incident(
    title: str,
    description: str,
    service: str,
) -> ClassificationResult:
    """
    Classify an incident using deterministic keyword rules.

    The classifier checks the incident title, description,
    and service name for known classification keywords.
    """

    searchable_text = (
        f"{title} {description} {service}"
    ).casefold()

    for category, keywords in CLASSIFICATION_RULES.items():
        matched_keywords = tuple(
            keyword
            for keyword in keywords
            if keyword in searchable_text
        )

        if matched_keywords:
            return ClassificationResult(
                category=category,
                matched_keywords=matched_keywords,
                explanation=(
                    f"Classified as {category} because "
                    f"the incident contains matching evidence: "
                    f"{', '.join(matched_keywords)}."
                ),
            )

    return ClassificationResult(
        category="unknown",
        matched_keywords=(),
        explanation=(
            "Insufficient keyword evidence to determine "
            "the incident category."
        ),
    )
