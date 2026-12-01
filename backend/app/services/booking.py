import logging
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import BookingTransitionError
from app.models.booking import Booking
from app.models.enums import BookingStatus
from app.models.service import Service
from app.models.user import User
from app.schemas.booking import AdminBookingFilters, BookingCreateRequest
from app.schemas.booking import CustomerBookingFilters

logger = logging.getLogger(__name__)

ACTIVE_BOOKING_STATUSES = (
    BookingStatus.PENDING,
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
)

BOOKING_TRANSITIONS: dict[BookingStatus, frozenset[BookingStatus]] = {
    BookingStatus.PENDING: frozenset(
        {BookingStatus.CONFIRMED, BookingStatus.CANCELLED}
    ),
    BookingStatus.CONFIRMED: frozenset(
        {BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED}
    ),
    BookingStatus.IN_PROGRESS: frozenset({BookingStatus.COMPLETED}),
    BookingStatus.COMPLETED: frozenset(),
    BookingStatus.CANCELLED: frozenset(),
}


def create_booking(
    db: Session, user: User, payload: BookingCreateRequest
) -> Booking:
    service = db.scalar(
        select(Service)
        .where(Service.id == payload.service_id, Service.is_active.is_(True))
        .with_for_update()
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )

    booking_start = datetime.combine(payload.booking_date, payload.start_time)
    if booking_start <= datetime.now():
        raise HTTPException(
            status_code=422,
            detail="Booking start must be in the future.",
        )

    occupied_slots = db.execute(
        select(func.count())
        .select_from(Booking)
        .where(
            Booking.service_id == service.id,
            Booking.booking_date == payload.booking_date,
            Booking.start_time == payload.start_time,
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
        )
    ).scalar_one()
    if occupied_slots >= get_settings().max_bookings_per_service_per_time_slot:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking slot is at capacity.",
        )

    booking = Booking(
        user_id=user.id,
        service_id=service.id,
        booking_date=payload.booking_date,
        start_time=payload.start_time,
        status=BookingStatus.PENDING,
        notes=payload.notes,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    logger.info("Created booking %s for user %s", booking.id, user.id)
    return booking


def list_customer_bookings(
    db: Session, user_id: int, filters: CustomerBookingFilters
) -> tuple[list[Booking], int]:
    conditions = [Booking.user_id == user_id]
    if filters.status is not None:
        conditions.append(Booking.status == filters.status)

    total = db.execute(
        select(func.count()).select_from(Booking).where(*conditions)
    ).scalar_one()
    sort_column = {
        "id": Booking.id,
        "booking_date": Booking.booking_date,
        "start_time": Booking.start_time,
        "created_at": Booking.created_at,
    }[filters.sort_by]
    sort_expression = (
        sort_column.asc() if filters.sort_order == "asc" else sort_column.desc()
    )
    statement = (
        select(Booking)
        .options(joinedload(Booking.service))
        .where(*conditions)
        .order_by(sort_expression, Booking.start_time.asc(), Booking.id.asc())
        .offset((filters.page - 1) * filters.size)
        .limit(filters.size)
    )
    return list(db.scalars(statement).all()), total


def get_customer_booking(db: Session, user_id: int, booking_id: int) -> Booking:
    booking = db.scalar(
        select(Booking).where(
            Booking.id == booking_id,
            Booking.user_id == user_id,
        )
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )
    return booking


def list_admin_bookings(
    db: Session, filters: AdminBookingFilters
) -> tuple[list[Booking], int]:
    conditions = []
    if filters.status is not None:
        conditions.append(Booking.status == filters.status)
    if filters.date_from is not None:
        conditions.append(Booking.booking_date >= filters.date_from)
    if filters.date_to is not None:
        conditions.append(Booking.booking_date <= filters.date_to)

    total = db.execute(
        select(func.count()).select_from(Booking).where(*conditions)
    ).scalar_one()
    sort_column = {
        "id": Booking.id,
        "booking_date": Booking.booking_date,
        "start_time": Booking.start_time,
        "status": Booking.status,
        "created_at": Booking.created_at,
    }[filters.sort_by]
    sort_expression = (
        sort_column.asc() if filters.sort_order == "asc" else sort_column.desc()
    )
    statement = (
        select(Booking)
        .options(joinedload(Booking.service), joinedload(Booking.user))
        .where(*conditions)
        .order_by(sort_expression, Booking.id.asc())
        .offset((filters.page - 1) * filters.size)
        .limit(filters.size)
    )
    return list(db.scalars(statement).all()), total


def get_admin_booking(db: Session, booking_id: int) -> Booking:
    booking = db.scalar(
        select(Booking)
        .options(joinedload(Booking.service), joinedload(Booking.user))
        .where(Booking.id == booking_id)
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )
    return booking


def _apply_transition(booking: Booking, target: BookingStatus) -> None:
    if target not in BOOKING_TRANSITIONS[booking.status]:
        raise BookingTransitionError(
            f"Booking cannot transition from {booking.status.value} to {target.value}."
        )
    booking.status = target


def transition_booking_status(
    db: Session, booking_id: int, target: BookingStatus
) -> Booking:
    booking = get_admin_booking(db, booking_id)
    _apply_transition(booking, target)
    db.commit()
    db.refresh(booking)
    logger.info("Changed booking %s status to %s", booking.id, booking.status.value)
    return booking


def cancel_customer_booking(db: Session, user_id: int, booking_id: int) -> Booking:
    booking = get_customer_booking(db, user_id, booking_id)
    if booking.status not in {BookingStatus.PENDING, BookingStatus.CONFIRMED}:
        _apply_transition(booking, BookingStatus.CANCELLED)

    booking_start = datetime.combine(booking.booking_date, booking.start_time)
    cutoff = timedelta(hours=get_settings().cancellation_min_hours_before_start)
    if booking_start - datetime.now() <= cutoff:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking is inside the cancellation cutoff.",
        )

    _apply_transition(booking, BookingStatus.CANCELLED)
    db.commit()
    db.refresh(booking)
    logger.info("Customer %s cancelled booking %s", user_id, booking.id)
    return booking
