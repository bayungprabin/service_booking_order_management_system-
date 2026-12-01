from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_role
from app.models.enums import UserRole
from app.models.user import User
from app.realtime.booking_events import booking_event_connections
from app.schemas.booking import (
    BookingCreateRequest,
    BookingPageResponse,
    BookingResponse,
    CustomerBookingFilters,
)
from app.schemas.booking_events import BookingStatusChangedEvent
from app.schemas.errors import error_responses
from app.services.booking import (
    cancel_customer_booking,
    create_booking,
    get_customer_booking,
    list_customer_bookings,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a customer booking",
    responses=error_responses(401, 403, 404, 409, 422, 500),
)
def create(
    payload: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    return create_booking(db, current_user, payload)


@router.get(
    "",
    response_model=BookingPageResponse,
    summary="List the customer's bookings",
    responses=error_responses(401, 403, 422, 500),
)
def list_own(
    filters: Annotated[CustomerBookingFilters, Query()],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingPageResponse:
    items, total = list_customer_bookings(db, current_user.id, filters)
    return BookingPageResponse(
        items=items, total=total, page=filters.page, size=filters.size
    )


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="Get a booking owned by the customer",
    responses=error_responses(401, 403, 404, 500),
)
def read_own(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    return get_customer_booking(db, current_user.id, booking_id)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    summary="Cancel an eligible customer booking",
    responses=error_responses(401, 403, 404, 409, 500),
)
def cancel(
    booking_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    booking = cancel_customer_booking(db, current_user.id, booking_id)
    background_tasks.add_task(
        booking_event_connections.broadcast_booking_update,
        booking.user_id,
        BookingStatusChangedEvent(booking_id=booking.id, status=booking.status),
    )
    return booking
