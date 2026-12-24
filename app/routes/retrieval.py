
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.routes.runbooks import get_db
from app.schemas.retrieval import (
    RunbookSearchRequest,
    RunbookSearchResponse,
)
from app.services.runbook_retrieval import (
    retrieve_hybrid_runbooks,
    retrieve_similar_runbooks,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/retrieval",
    tags=["Runbook Retrieval"],
)


@router.post(
    "/runbooks",
    response_model=RunbookSearchResponse,
)
def search_runbooks(
    request: RunbookSearchRequest,
    db: Session = Depends(get_db),
) -> RunbookSearchResponse:
    """
    Retrieve runbooks using semantic vector search.
    """

    try:
        results = retrieve_similar_runbooks(
            db=db,
            query=request.query,
            limit=request.limit,
        )

        return RunbookSearchResponse(
            query=request.query,
            total_results=len(results),
            results=results,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Semantic retrieval database error")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve relevant runbooks.",
        ) from exc

    except Exception as exc:
        logger.exception("Semantic retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve relevant runbooks.",
        ) from exc


@router.post(
    "/runbooks/hybrid",
    response_model=RunbookSearchResponse,
)
def search_runbooks_hybrid(
    request: RunbookSearchRequest,
    db: Session = Depends(get_db),
) -> RunbookSearchResponse:
    """
    Retrieve runbooks using hybrid semantic and keyword search.
    """

    try:
        results = retrieve_hybrid_runbooks(
            db=db,
            query=request.query,
            limit=request.limit,
        )

        return RunbookSearchResponse(
            query=request.query,
            total_results=len(results),
            results=results,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Hybrid retrieval database error")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve relevant runbooks.",
        ) from exc

    except Exception as exc:
        logger.exception("Hybrid retrieval failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve relevant runbooks.",
        ) from exc