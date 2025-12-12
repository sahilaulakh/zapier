from fastapi import FastAPI

from app.config import get_settings
from app.routes import router

app = FastAPI(
    title="Apps Analytics API",
    description="API for querying app analytics data from Databricks",
    version="1.0.0",
)

app.include_router(router)


@app.get("/health")
def health_check() -> dict:
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.api.host,
        port=settings.api.port,
        reload=settings.api.debug,
    )
