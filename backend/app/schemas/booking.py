from datetime import date, datetime, time
from typing import Literal

from pydantic import (
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models.enums import BookingStatus


class BookingCreateRequest(BaseModel):
    service_id: int = Field(gt=0)
    booking_date: date
    start_time: time
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("start_time")
    @classmethod
    def start_time_is_naive(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("start_time must not include a timezone.")
        return value


class BookingStatusRequest(BaseModel):
    status: BookingStatus


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    service_id: int
    service_name: str = Field(validation_alias=AliasPath("service", "name"))
    booking_date: date
    start_time: time
    status: BookingStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class BookingPageResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    size: int


class AdminBookingResponse(BookingResponse):
    customer_full_name: str = Field(validation_alias=AliasPath("user", "full_name"))


class AdminBookingPageResponse(BaseModel):
    items: list[AdminBookingResponse]
    total: int
    page: int
    size: int


class CustomerBookingFilters(BaseModel):
    status: BookingStatus | None = None
    sort_by: Literal["id", "booking_date", "start_time", "created_at"] = (
        "booking_date"
    )
    sort_order: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)


class AdminBookingFilters(CustomerBookingFilters):
    date_from: date | None = None
    date_to: date | None = None
    sort_by: Literal[
        "id", "booking_date", "start_time", "status", "created_at"
    ] = "id"
    sort_order: Literal["asc", "desc"] = "asc"

    @model_validator(mode="after")
    def date_range_is_valid(self) -> "AdminBookingFilters":
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_from > self.date_to
        ):
            raise ValueError("date_from cannot be after date_to.")
        return self
