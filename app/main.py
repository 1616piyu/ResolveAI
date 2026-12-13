
from fastapi import FastAPI

from app.routes.incidents import router as incidents_router


app = FastAPI(
    title="ResolveAI",
    description="AI-powered incident investigation system",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "resolveai",
    }


app.include_router(incidents_router)
