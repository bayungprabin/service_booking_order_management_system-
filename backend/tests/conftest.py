import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite+pysqlite://"
os.environ["JWT_SECRET_KEY"] = "test-only-signing-key-with-32-bytes"
os.environ.update(
    {
        "APP_NAME": "Service Booking API",
        "ENVIRONMENT": "test",
        "LOG_LEVEL": "INFO",
        "CORS_ORIGINS": "",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        "MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT": "3",
        "CANCELLATION_MIN_HOURS_BEFORE_START": "2",
    }
)

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def customer_token(engine: Engine) -> str:
    with Session(engine) as db:
        customer = User(
            email="rbac-customer@example.com",
            full_name="RBAC Customer",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.CUSTOMER,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
        return create_access_token(customer.id)


@pytest.fixture
def admin_token(engine: Engine) -> str:
    with Session(engine) as db:
        admin = User(
            email="rbac-admin@example.com",
            full_name="RBAC Admin",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.ADMIN,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return create_access_token(admin.id)
