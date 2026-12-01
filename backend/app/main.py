import logging

from fastapi import FastAPI

from app.api.v1.routes.admin_bookings import router as admin_bookings_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.bookings import router as bookings_router
from app.api.v1.routes.services import router as services_router
from app.api.v1.routes.users import router as users_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.schemas.health import HealthResponse

settings = get_settings()
configure_logging(settings.log_level)

logger = logging.getLogger(__name__)
app = FastAPI(title=settings.app_name)
register_exception_handlers(app)
app.include_router(auth_router)
app.include_router(services_router)
app.include_router(bookings_router)
app.include_router(admin_bookings_router)
app.include_router(users_router)
logger.info("Application configured for %s", settings.environment)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
