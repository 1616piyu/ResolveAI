
import logging

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import engine
from app.routes.incidents import router as incidents_router
from app.routes.runbooks import router as runbooks_router
from app.routes.retrieval import router as retrieval_router


logger = logging.getLogger(__name__)


app = FastAPI(
    title="ResolveAI",
    description="AI-powered incident investigation system",
    version="0.2.0",
)


# --------------------------------------------------
# CORS configuration
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Application liveness check
# --------------------------------------------------

@app.get("/health", tags=["System"])
def health_check():
    """
    Confirm that the ResolveAI application is running.
    This endpoint does not depend on PostgreSQL.
    """

    return {
        "status": "healthy",
        "service": "resolveai",
    }


# --------------------------------------------------
# Database readiness check
# --------------------------------------------------

@app.get("/ready", tags=["System"])
def readiness_check():
    """
    Verify that ResolveAI can communicate with PostgreSQL.
    """

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "service": "resolveai",
            "database": "connected",
        }

    except SQLAlchemyError as exc:
        logger.exception(
            "ResolveAI readiness check failed: database unavailable"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "service": "resolveai",
                "database": "unavailable",
            },
        ) from exc


# --------------------------------------------------
# Register API routes
# --------------------------------------------------

app.include_router(incidents_router)
app.include_router(runbooks_router)
app.include_router(retrieval_router)
