
import os

# Select the dedicated test database before importing the engine.
os.environ["DB_NAME"] = "resolveai_test"

import pytest
from sqlalchemy import delete, select

from app.database import Base, SessionLocal, engine
from app.models.runbook import RunbookChunk
import app.services.runbook_ingestion as ingestion


@pytest.fixture(scope="module", autouse=True)
def prepare_test_database():
    """Prepare tables only in the dedicated test database."""

    if engine.url.database != "resolveai_test":
        raise RuntimeError(
            f"Unsafe database selected: {engine.url.database}"
        )

    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def clean_runbook_chunks():
    """Remove test runbook records before and after each test."""

    with engine.begin() as connection:
        connection.execute(delete(RunbookChunk))

    yield

    with engine.begin() as connection:
        connection.execute(delete(RunbookChunk))


def test_ingest_runbook_persists_chunks(monkeypatch):
    """Verify runbook chunks and embeddings are saved in PostgreSQL."""

    def fake_generate_embeddings(chunks):
        return [
            [0.1] * ingestion.EMBEDDING_DIMENSION
            for _ in chunks
        ]

    monkeypatch.setattr(
        ingestion,
        "generate_embeddings",
        fake_generate_embeddings,
    )

    with SessionLocal() as db:
        records = ingestion.ingest_runbook(
            db=db,
            title="PostgreSQL Troubleshooting",
            source="test-runbook.md",
            content=(
                "Check database connectivity and inspect "
                "PostgreSQL connection timeout errors."
            ),
            metadata={"service": "database"},
        )

        assert len(records) == 1
        assert records[0].title == "PostgreSQL Troubleshooting"
        assert records[0].source == "test-runbook.md"
        assert records[0].metadata_json == {"service": "database"}
        assert len(records[0].embedding) == 384

        saved_records = db.execute(
            select(RunbookChunk).where(
                RunbookChunk.id == records[0].id
            )
        ).scalars().all()

        assert len(saved_records) == 1
        assert saved_records[0].content == records[0].content
        assert len(saved_records[0].embedding) == 384
