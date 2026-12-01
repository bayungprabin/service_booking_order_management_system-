import logging

from fastapi import FastAPI

from app.core.config import Settings
from app.core.logging import configure_logging
from app.schemas.health import HealthResponse

settings = Settings()
configure_logging(settings.log_level)

logger = logging.getLogger(__name__)
app = FastAPI(title=settings.app_name)
logger.info("Application configured for %s", settings.environment)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
