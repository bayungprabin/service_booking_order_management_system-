from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ServiceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    price: Decimal = Field(ge=Decimal("0"), max_digits=10, decimal_places=2)
    duration_minutes: int = Field(gt=0)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank.")
        return normalized


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    price: Decimal | None = Field(
        default=None, ge=Decimal("0"), max_digits=10, decimal_places=2
    )
    duration_minutes: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def update_has_valid_fields(self) -> "ServiceUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one service field must be provided.")
        for field in ("name", "price", "duration_minutes"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class PriceUpdateRequest(BaseModel):
    price: Decimal = Field(ge=Decimal("0"), max_digits=10, decimal_places=2)


class AvailabilityUpdateRequest(BaseModel):
    is_active: bool


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    price: Decimal
    duration_minutes: int
    is_active: bool


class ServicePageResponse(BaseModel):
    items: list[ServiceResponse]
    total: int
    page: int
    size: int


class ServiceFilters(BaseModel):
    search: str | None = Field(default=None, max_length=255)
    min_price: Decimal | None = Field(
        default=None, ge=Decimal("0"), max_digits=10, decimal_places=2
    )
    max_price: Decimal | None = Field(
        default=None, ge=Decimal("0"), max_digits=10, decimal_places=2
    )
    sort_by: Literal["id", "name", "price", "duration_minutes", "created_at"] = "id"
    sort_order: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def price_bounds_are_valid(self) -> "ServiceFilters":
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price cannot exceed max_price.")
        return self
