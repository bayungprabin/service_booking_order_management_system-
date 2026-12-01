from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_role
from app.models.enums import BookingStatus, UserRole
from app.realtime.booking_events import booking_event_connections
from app.schemas.booking import (
    AdminBookingPageResponse,
    AdminBookingResponse,
    AdminBookingFilters,
    BookingStatusRequest,
)
from app.schemas.booking_events import BookingStatusChangedEvent
from app.schemas.errors import error_responses
from app.services.booking import (
    get_admin_booking,
    list_admin_bookings,
    transition_booking_status,
)

router = APIRouter(
    prefix="/admin/bookings",
    tags=["admin bookings"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)


@router.get(
    "",
    response_model=AdminBookingPageResponse,
    summary="List and filter all bookings",
    responses=error_responses(401, 403, 422, 500),
)
def list_all(
    filters: Annotated[AdminBookingFilters, Query()],
    db: Session = Depends(get_db),
) -> AdminBookingPageResponse:
    items, total = list_admin_bookings(db, filters)
    return AdminBookingPageResponse(
        items=items, total=total, page=filters.page, size=filters.size
    )


@router.get(
    "/{booking_id}",
    response_model=AdminBookingResponse,
    summary="Get any booking by ID",
    responses=error_responses(401, 403, 404, 500),
)
def read(booking_id: int, db: Session = Depends(get_db)) -> AdminBookingResponse:
    return get_admin_booking(db, booking_id)


@router.patch(
    "/{booking_id}/status",
    response_model=AdminBookingResponse,
    summary="Change a booking status",
    responses=error_responses(401, 403, 404, 409, 422, 500),
)
def update_status(
    booking_id: int,
    payload: BookingStatusRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> AdminBookingResponse:
    booking = transition_booking_status(db, booking_id, payload.status)
    background_tasks.add_task(
        booking_event_connections.broadcast_booking_update,
        booking.user_id,
        BookingStatusChangedEvent(booking_id=booking.id, status=booking.status),
    )
    return booking
