from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_role
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.booking import (
    BookingCreateRequest,
    BookingPageResponse,
    BookingResponse,
    CustomerBookingFilters,
)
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
)
def create(
    payload: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    return create_booking(db, current_user, payload)


@router.get("", response_model=BookingPageResponse)
def list_own(
    filters: Annotated[CustomerBookingFilters, Query()],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingPageResponse:
    items, total = list_customer_bookings(db, current_user.id, filters)
    return BookingPageResponse(
        items=items, total=total, page=filters.page, size=filters.size
    )


@router.get("/{booking_id}", response_model=BookingResponse)
def read_own(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    return get_customer_booking(db, current_user.id, booking_id)


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
def cancel(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CUSTOMER)),
) -> BookingResponse:
    return cancel_customer_booking(db, current_user.id, booking_id)
