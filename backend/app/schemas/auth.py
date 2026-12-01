from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password
from app.models.enums import UserRole


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def full_name_is_not_blank(cls, full_name: str) -> str:
        normalized_name = full_name.strip()
        if not normalized_name:
            raise ValueError("Full name cannot be blank.")
        return normalized_name

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, password: str) -> str:
        return validate_password(password)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, password: str) -> str:
        return validate_password(password)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool


class UserPageResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    size: int


class UserFilters(BaseModel):
    role: UserRole | None = None
    search: str | None = Field(default=None, max_length=255)
    sort_by: Literal["id", "email", "full_name", "created_at"] = "id"
    sort_order: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
