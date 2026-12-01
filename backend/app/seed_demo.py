import logging
from decimal import Decimal

from pydantic import EmailStr, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, validate_password
from app.db.session import get_session_factory
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User

logger = logging.getLogger(__name__)


class DemoSeedSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    admin_email: EmailStr = Field(validation_alias="DEMO_ADMIN_EMAIL")
    admin_password: SecretStr = Field(
        min_length=8, validation_alias="DEMO_ADMIN_PASSWORD"
    )
    customer_email: EmailStr = Field(validation_alias="DEMO_CUSTOMER_EMAIL")
    customer_password: SecretStr = Field(
        min_length=8, validation_alias="DEMO_CUSTOMER_PASSWORD"
    )

    @field_validator("admin_password", "customer_password")
    @classmethod
    def validate_password_length(cls, password: SecretStr) -> SecretStr:
        validate_password(password.get_secret_value())
        return password


SAMPLE_SERVICES = (
    (
        "Home Cleaning",
        "Standard residential cleaning service.",
        Decimal("75.00"),
        90,
    ),
    (
        "Plumbing Repair",
        "General plumbing inspection and repair.",
        Decimal("85.00"),
        60,
    ),
    (
        "Electrical Inspection",
        "Residential electrical safety inspection.",
        Decimal("65.00"),
        45,
    ),
)


def load_seed_settings() -> DemoSeedSettings:
    try:
        return DemoSeedSettings()
    except ValidationError as error:
        env_names = {
            "admin_email": "DEMO_ADMIN_EMAIL",
            "admin_password": "DEMO_ADMIN_PASSWORD",
            "customer_email": "DEMO_CUSTOMER_EMAIL",
            "customer_password": "DEMO_CUSTOMER_PASSWORD",
        }
        invalid_variables = sorted(
            {
                env_names.get(str(issue["loc"][0]), str(issue["loc"][0]))
                for issue in error.errors()
            }
        )
        raise SystemExit(
            "Missing or invalid demo seed environment variables: "
            + ", ".join(invalid_variables)
        ) from None


def create_demo_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: UserRole,
) -> bool:
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user is not None:
        if existing_user.role != role:
            raise RuntimeError(
                f"Existing account {email} does not have the expected {role.value} role."
            )
        return False

    db.add(
        User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=role,
        )
    )
    return True


def create_demo_services(db: Session) -> int:
    created = 0
    for name, description, price, duration_minutes in SAMPLE_SERVICES:
        if db.scalar(select(Service.id).where(Service.name == name)) is not None:
            continue
        db.add(
            Service(
                name=name,
                description=description,
                price=price,
                duration_minutes=duration_minutes,
            )
        )
        created += 1
    return created


def main() -> None:
    settings = load_seed_settings()
    admin_email = str(settings.admin_email).strip().lower()
    customer_email = str(settings.customer_email).strip().lower()
    if admin_email == customer_email:
        raise SystemExit("Demo administrator and customer emails must differ.")

    with get_session_factory()() as db, db.begin():
        users_created = sum(
            (
                create_demo_user(
                    db,
                    email=admin_email,
                    full_name="Demo Administrator",
                    password=settings.admin_password.get_secret_value(),
                    role=UserRole.ADMIN,
                ),
                create_demo_user(
                    db,
                    email=customer_email,
                    full_name="Demo Customer",
                    password=settings.customer_password.get_secret_value(),
                    role=UserRole.CUSTOMER,
                ),
            )
        )
        services_created = create_demo_services(db)

    logger.info(
        "Demo seed complete users_created=%d services_created=%d",
        users_created,
        services_created,
    )
    print(
        f"Demo data ready. Created {users_created} users and "
        f"{services_created} services."
    )


if __name__ == "__main__":
    main()
