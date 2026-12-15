
from dataclasses import dataclass


@dataclass(frozen=True)
class ClassificationResult:
    category: str
    matched_keywords: tuple[str, ...]
    explanation: str
    scores: tuple[tuple[str, int], ...]
    tied_categories: tuple[str, ...]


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
        "database connection",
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
        "dns failure",
        "dns",
        "network timeout",
        "network",
        "connection refused",
        "connection reset",
        "packet loss",
        "gateway timeout",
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


def get_non_overlapping_matches(
    searchable_text: str,
    keywords: tuple[str, ...],
) -> tuple[str, ...]:
    """
    Find matching keywords without counting overlapping
    text evidence more than once.

    Longer phrases take priority over shorter phrases
    when they overlap.
    """

    matches = []

    for keyword in keywords:
        start = searchable_text.find(keyword)

        if start != -1:
            end = start + len(keyword)
            matches.append((start, end, keyword))

    # Sort by starting position.
    # If two matches start at the same position,
    # prefer the longer keyword.
    matches.sort(
        key=lambda item: (item[0], -(item[1] - item[0]))
    )

    selected = []
    last_end = -1

    for start, end, keyword in matches:
        if start >= last_end:
            selected.append(keyword)
            last_end = end

    return tuple(selected)


def classify_incident(
    title: str,
    description: str,
    service: str,
) -> ClassificationResult:
    """
    Classify an incident using keyword-based scoring.

    Each distinct matching keyword contributes one point
    to its category.

    The category with the highest score is selected.

    If no category has evidence, or multiple categories
    have the same highest score, the result is unknown.
    """

    searchable_text = (
        f"{title} {description} {service}"
    ).casefold()

    category_matches: dict[str, tuple[str, ...]] = {}

    # Find matching keywords for every category.
    for category, keywords in CLASSIFICATION_RULES.items():

        matched_keywords = get_non_overlapping_matches(
            searchable_text,
            keywords,
        )

        if matched_keywords:
            category_matches[category] = matched_keywords

    # No matching evidence.
    if not category_matches:
        return ClassificationResult(
            category="unknown",
            matched_keywords=(),
            explanation=(
                "Insufficient keyword evidence to determine "
                "the incident category."
            ),
            scores=(),
            tied_categories=(),
        )

    # Calculate scores.
    category_scores = {
        category: len(keywords)
        for category, keywords in category_matches.items()
    }

    highest_score = max(category_scores.values())

    # Find categories with the highest score.
    top_categories = tuple(
        category
        for category, score in category_scores.items()
        if score == highest_score
    )

    # Sort scores from highest to lowest.
    scores = tuple(
        sorted(
            category_scores.items(),
            key=lambda item: (-item[1], item[0]),
        )
    )

    # Handle ambiguous classification.
    if len(top_categories) > 1:

        tied_keywords = tuple(
            keyword
            for category in top_categories
            for keyword in category_matches[category]
        )

        return ClassificationResult(
            category="unknown",
            matched_keywords=tied_keywords,
            explanation=(
                "Classification is ambiguous because multiple "
                "categories have the same highest score: "
                f"{', '.join(top_categories)}."
            ),
            scores=scores,
            tied_categories=top_categories,
        )

    # Select the category with the highest score.
    selected_category = top_categories[0]

    selected_keywords = category_matches[selected_category]

    return ClassificationResult(
        category=selected_category,
        matched_keywords=selected_keywords,
        explanation=(
            f"Classified as {selected_category} with a score "
            f"of {highest_score}. Matching evidence: "
            f"{', '.join(selected_keywords)}."
        ),
        scores=scores,
        tied_categories=(),
    )
