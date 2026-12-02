from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str
    environment: str
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    database_url: str
    cors_origins: str
    jwt_secret_key: SecretStr = Field(
        min_length=32,
        validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET_KEY"),
    )
    access_token_expire_minutes: int = Field(gt=0)
    refresh_token_expire_days: int = Field(default=30, gt=0)
    max_bookings_per_service_per_time_slot: int = Field(gt=0)
    cancellation_min_hours_before_start: int = Field(ge=0)

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError:
            raise ValueError("DATABASE_URL must be a valid SQLAlchemy URL.") from None

        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+psycopg")
        return url.render_as_string(hide_password=False)

    @property
    def cors_allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        variable_names = {
            "app_name": "APP_NAME",
            "environment": "ENVIRONMENT",
            "log_level": "LOG_LEVEL",
            "database_url": "DATABASE_URL",
            "cors_origins": "CORS_ORIGINS",
            "jwt_secret_key": "SECRET_KEY",
            "SECRET_KEY": "SECRET_KEY",
            "JWT_SECRET_KEY": "SECRET_KEY",
            "access_token_expire_minutes": "ACCESS_TOKEN_EXPIRE_MINUTES",
            "refresh_token_expire_days": "REFRESH_TOKEN_EXPIRE_DAYS",
            "max_bookings_per_service_per_time_slot": (
                "MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT"
            ),
            "cancellation_min_hours_before_start": (
                "CANCELLATION_MIN_HOURS_BEFORE_START"
            ),
        }
        invalid_variables = sorted(
            {
                variable_names.get(str(issue["loc"][0]), str(issue["loc"][0]).upper())
                for issue in error.errors()
            }
        )
        raise RuntimeError(
            "Missing or invalid environment variables: "
            + ", ".join(invalid_variables)
        ) from None
