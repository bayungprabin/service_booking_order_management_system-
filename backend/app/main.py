import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.routes.admin_bookings import router as admin_bookings_router
from app.api.v1.routes.admin_booking_events import router as admin_booking_events_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.bookings import router as bookings_router
from app.api.v1.routes.services import router as services_router
from app.api.v1.routes.users import router as users_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.db.session import get_db
from app.schemas.errors import error_responses
from app.schemas.health import HealthResponse

settings = get_settings()
configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


def create_app(app_settings: Settings | None = None) -> FastAPI:
    selected_settings = app_settings or get_settings()
    application = FastAPI(
        title=selected_settings.app_name,
        debug=False,
        openapi_tags=[
            {"name": "health", "description": "API availability checks."},
            {"name": "auth", "description": "Registration and token authentication."},
            {"name": "services", "description": "Public browsing and service management."},
            {"name": "bookings", "description": "Customer booking operations."},
            {
                "name": "admin bookings",
                "description": "Administrator booking management.",
            },
            {"name": "users", "description": "Administrator user management."},
        ],
    )
    register_exception_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=selected_settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RequestLoggingMiddleware)
    application.include_router(auth_router)
    application.include_router(services_router)
    application.include_router(bookings_router)
    application.include_router(admin_bookings_router)
    application.include_router(admin_booking_events_router)
    application.include_router(users_router)

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["health"],
        summary="Check API health",
        responses=error_responses(500),
    )
    def health(db: Session = Depends(get_db)) -> HealthResponse:
        db.execute(text("SELECT 1"))
        return HealthResponse(status="ok")

    logger.info("Application configured for %s", selected_settings.environment)
    return application


app = create_app(settings)
