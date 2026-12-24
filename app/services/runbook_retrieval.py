
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.runbook import RunbookChunk
from app.services.runbook_ingestion import generate_embeddings


def retrieve_similar_runbooks(
    db: Session,
    query: str,
    limit: int = 5,
) -> list[RunbookChunk]:
    """
    Retrieve runbook chunks using vector similarity.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Limit must be an integer.")

    if limit < 1 or limit > 20:
        raise ValueError("Limit must be between 1 and 20.")

    query_embedding = generate_embeddings([query.strip()])[0]

    distance = RunbookChunk.embedding.cosine_distance(
        query_embedding
    )

    statement = (
        select(RunbookChunk)
        .order_by(distance)
        .limit(limit)
    )

    return list(db.execute(statement).scalars().all())


def retrieve_hybrid_runbooks(
    db: Session,
    query: str,
    limit: int = 5,
    semantic_weight: float = 0.7,
    keyword_weight: float = 0.3,
) -> list[RunbookChunk]:
    """
    Retrieve runbooks using combined semantic and keyword ranking.

    Semantic search uses pgvector cosine similarity.
    Keyword search uses PostgreSQL full-text search.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Limit must be an integer.")

    if limit < 1 or limit > 20:
        raise ValueError("Limit must be between 1 and 20.")

    weights = (semantic_weight, keyword_weight)

    if any(
        not isinstance(weight, (int, float))
        or isinstance(weight, bool)
        or not math.isfinite(weight)
        or weight < 0
        for weight in weights
    ):
        raise ValueError("Search weights must be finite non-negative numbers.")

    if semantic_weight + keyword_weight == 0:
        raise ValueError("Search weights must not both be zero.")

    normalized_query = query.strip()

    query_embedding = generate_embeddings([normalized_query])[0]

    semantic_distance = RunbookChunk.embedding.cosine_distance(
        query_embedding
    )

    semantic_score = 1.0 / (1.0 + semantic_distance)

    search_vector = func.to_tsvector(
        "english",
        RunbookChunk.content + " " + RunbookChunk.title,
    )

    search_query = func.plainto_tsquery(
        "english",
        normalized_query,
    )

    keyword_score = func.ts_rank_cd(
        search_vector,
        search_query,
    )

    combined_score = (
        semantic_weight * semantic_score
        + keyword_weight * keyword_score
    )

    statement = (
        select(RunbookChunk)
        .where(
            search_vector.bool_op("@@")(search_query)
            | (semantic_distance < 1.0)
        )
        .order_by(combined_score.desc())
        .limit(limit)
    )

    return list(db.execute(statement).scalars().all())