
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.schemas.runbook import (
    RunbookCreate,
    RunbookIngestionResponse,
)
from app.services.runbook_ingestion import ingest_runbook


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/runbooks",
    tags=["Runbooks"],
)


def get_db():
    """Provide a database session for the request."""

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@router.post(
    "",
    response_model=RunbookIngestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_runbook(
    runbook: RunbookCreate,
    db: Session = Depends(get_db),
) -> RunbookIngestionResponse:
    """Ingest runbook content and store its embedded chunks."""

    try:
        chunks = ingest_runbook(
            db=db,
            title=runbook.title,
            source=runbook.source,
            content=runbook.content,
            metadata=runbook.metadata,
        )

        return RunbookIngestionResponse(
            message="Runbook ingested successfully.",
            total_chunks=len(chunks),
            chunks=chunks,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Runbook database operation failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to ingest runbook. Please try again later.",
        ) from exc

    except Exception as exc:
        logger.exception("Runbook ingestion failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to ingest runbook. Please try again later.",
        ) from exc