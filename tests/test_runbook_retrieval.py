
import os

os.environ["DB_NAME"] = "resolveai_test"

import pytest
from sqlalchemy import delete

from app.database import SessionLocal, engine
from app.models.runbook import RunbookChunk
import app.services.runbook_retrieval as retrieval


@pytest.fixture(scope="module", autouse=True)
def verify_test_database():
    if engine.url.database != "resolveai_test":
        raise RuntimeError(
            f"Unsafe database selected: {engine.url.database}"
        )


@pytest.fixture(autouse=True)
def clean_runbook_chunks():
    with engine.begin() as connection:
        connection.execute(delete(RunbookChunk))

    yield

    with engine.begin() as connection:
        connection.execute(delete(RunbookChunk))


def fake_embedding(chunks):
    return [[0.1] * 384 for _ in chunks]


def test_retrieve_similar_runbooks(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "generate_embeddings",
        fake_embedding,
    )

    with SessionLocal() as db:
        db.add(
            RunbookChunk(
                title="PostgreSQL Troubleshooting",
                source="postgresql.md",
                content="Check PostgreSQL connection timeouts.",
                embedding=[0.1] * 384,
                metadata_json={"service": "postgresql"},
            )
        )
        db.commit()

        results = retrieval.retrieve_similar_runbooks(
            db=db,
            query="Database connection timeout",
            limit=5,
        )

        assert len(results) == 1
        assert results[0].title == "PostgreSQL Troubleshooting"


def test_retrieve_rejects_empty_query():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            retrieval.retrieve_similar_runbooks(
                db=db,
                query="   ",
            )


def test_retrieve_rejects_invalid_limit():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            retrieval.retrieve_similar_runbooks(
                db=db,
                query="PostgreSQL timeout",
                limit=0,
            )


def test_hybrid_retrieval_finds_keyword_match(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "generate_embeddings",
        fake_embedding,
    )

    with SessionLocal() as db:
        db.add(
            RunbookChunk(
                title="PostgreSQL Troubleshooting",
                source="postgresql.md",
                content="Check PostgreSQL connection timeout errors.",
                embedding=[0.1] * 384,
                metadata_json={"service": "postgresql"},
            )
        )
        db.commit()

        results = retrieval.retrieve_hybrid_runbooks(
            db=db,
            query="PostgreSQL connection timeout",
            limit=5,
        )

        assert len(results) >= 1
        assert results[0].title == "PostgreSQL Troubleshooting"


def test_hybrid_retrieval_rejects_empty_query():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            retrieval.retrieve_hybrid_runbooks(
                db=db,
                query="   ",
            )


def test_hybrid_retrieval_rejects_invalid_limit():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            retrieval.retrieve_hybrid_runbooks(
                db=db,
                query="PostgreSQL timeout",
                limit=0,
            )
