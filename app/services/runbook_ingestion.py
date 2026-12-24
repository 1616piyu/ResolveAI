
from functools import lru_cache
from typing import Any

from sentence_transformers import SentenceTransformer
from sqlalchemy.orm import Session

from app.models.runbook import RunbookChunk


# --------------------------------------------------
# 1. Embedding model configuration
# --------------------------------------------------

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def load_embedding_model() -> SentenceTransformer:
    """
    Load the embedding model once and reuse it.
    CPU is used for compatibility with local development.
    """
    return SentenceTransformer(
        MODEL_NAME,
        device="cpu",
    )


# --------------------------------------------------
# 2. Text chunking
# --------------------------------------------------

def chunk_text(
    text: str,
    chunk_size: int = 180,
    overlap: int = 30,
) -> list[str]:
    """
    Split text into smaller word-based chunks.

    Each chunk overlaps with the previous chunk
    to preserve context between neighbouring sections.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Runbook content cannot be empty.")

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size

        chunk = " ".join(words[start:end])

        if chunk.strip():
            chunks.append(chunk)

        if end >= len(words):
            break

        start = end - overlap

    return chunks


# --------------------------------------------------
# 3. Generate vector embeddings
# --------------------------------------------------

def generate_embeddings(
    chunks: list[str],
) -> list[list[float]]:
    """
    Convert text chunks into 384-dimensional embeddings.
    """

    if not chunks:
        return []

    model = load_embedding_model()

    vectors = model.encode(
        chunks,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    embeddings = [
        vector.astype(float).tolist()
        for vector in vectors
    ]

    for embedding in embeddings:
        if len(embedding) != EMBEDDING_DIMENSION:
            raise ValueError(
                "Generated embedding has an unexpected dimension."
            )

    return embeddings


# --------------------------------------------------
# 4. Store runbook chunks in PostgreSQL
# --------------------------------------------------

def ingest_runbook(
    db: Session,
    title: str,
    source: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> list[RunbookChunk]:
    """
    Split a runbook, generate embeddings,
    and save all chunks in PostgreSQL.
    """

    title = title.strip()
    source = source.strip()

    if not title or len(title) > 200:
        raise ValueError("Title must contain 1 to 200 characters.")

    if not source or len(source) > 500:
        raise ValueError("Source must contain 1 to 500 characters.")

    chunks = chunk_text(content)

    embeddings = generate_embeddings(chunks)

    records = [
        RunbookChunk(
            title=title,
            source=source,
            content=chunk,
            embedding=embedding,
            metadata_json=metadata or {},
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]

    try:
        db.add_all(records)
        db.commit()

        for record in records:
            db.refresh(record)

        return records

    except Exception:
        db.rollback()
        raise