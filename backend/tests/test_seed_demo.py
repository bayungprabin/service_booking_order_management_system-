import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.models
from app.core.security import verify_password
from app.db.base import Base
from app.models.enums import UserRole
from app.models.service import Service
from app.models.user import User


def test_demo_seed_command_is_idempotent_and_uses_environment_passwords(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "demo.sqlite"
    database_url = f"sqlite+pysqlite:///{database_path}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    engine.dispose()

    environment = os.environ.copy()
    environment.update(
        {
            "APP_NAME": "Service Booking API",
            "ENVIRONMENT": "test",
            "LOG_LEVEL": "INFO",
            "DATABASE_URL": database_url,
            "CORS_ORIGINS": "",
            "SECRET_KEY": "seed-test-secret-key-with-at-least-32-bytes",
            "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
            "MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT": "3",
            "CANCELLATION_MIN_HOURS_BEFORE_START": "2",
            "DEMO_ADMIN_EMAIL": "admin@demo.example",
            "DEMO_ADMIN_PASSWORD": "admin-demo-password",
            "DEMO_CUSTOMER_EMAIL": "customer@demo.example",
            "DEMO_CUSTOMER_PASSWORD": "customer-demo-password",
        }
    )
    environment.pop("JWT_SECRET_KEY", None)
    backend_path = Path(__file__).resolve().parents[1]

    for _ in range(2):
        result = subprocess.run(
            [sys.executable, "-m", "app.seed_demo"],
            cwd=backend_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "admin-demo-password" not in result.stdout + result.stderr
        assert "customer-demo-password" not in result.stdout + result.stderr

    engine = create_engine(database_url)
    with Session(engine) as db:
        admin = db.scalar(select(User).where(User.email == "admin@demo.example"))
        customer = db.scalar(
            select(User).where(User.email == "customer@demo.example")
        )
        user_count = db.scalar(select(func.count()).select_from(User))
        service_count = db.scalar(select(func.count()).select_from(Service))

        assert admin is not None
        assert admin.role == UserRole.ADMIN
        assert verify_password("admin-demo-password", admin.hashed_password)
        assert customer is not None
        assert customer.role == UserRole.CUSTOMER
        assert verify_password("customer-demo-password", customer.hashed_password)
        assert user_count == 2
        assert service_count >= 3
    engine.dispose()


def test_demo_seed_command_names_missing_environment_settings(
    tmp_path: Path,
) -> None:
    environment = os.environ.copy()
    environment.update(
        {
            "APP_NAME": "Service Booking API",
            "ENVIRONMENT": "test",
            "LOG_LEVEL": "INFO",
            "DATABASE_URL": f"sqlite+pysqlite:///{tmp_path / 'unused.sqlite'}",
            "CORS_ORIGINS": "",
            "SECRET_KEY": "seed-test-secret-key-with-at-least-32-bytes",
            "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
            "MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT": "3",
            "CANCELLATION_MIN_HOURS_BEFORE_START": "2",
            "DEMO_ADMIN_EMAIL": "admin@demo.example",
            "DEMO_CUSTOMER_EMAIL": "customer@demo.example",
            "DEMO_CUSTOMER_PASSWORD": "customer-demo-password",
        }
    )
    environment.pop("JWT_SECRET_KEY", None)
    environment.pop("DEMO_ADMIN_PASSWORD", None)
    backend_path = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        [sys.executable, "-m", "app.seed_demo"],
        cwd=backend_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "DEMO_ADMIN_PASSWORD" in result.stderr
    assert "customer-demo-password" not in result.stderr
