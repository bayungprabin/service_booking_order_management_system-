from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.models.enums import BookingStatus


class BookingEventsHandshake(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: StrictStr = Field(min_length=1)


class BookingEventsReady(BaseModel):
    type: Literal["connection.ready"] = "connection.ready"


class BookingStatusChangedEvent(BaseModel):
    type: Literal["booking.updated"] = "booking.updated"
    booking_id: int = Field(gt=0)
    status: BookingStatus
