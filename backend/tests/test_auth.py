import asyncio
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "test-only-signing-key-with-32-bytes")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.deps import require_role
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    def override_get_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_register_login_and_get_current_user(client: TestClient) -> None:
    registration = client.post(
        "/auth/register",
        json={
            "email": "customer@example.com",
            "full_name": "Test Customer",
            "password": "a-secure-password",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["role"] == "CUSTOMER"
    assert "hashed_password" not in registration.json()

    login = client.post(
        "/auth/login",
        json={"email": "CUSTOMER@example.com", "password": "a-secure-password"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert login.json()["token_type"] == "bearer"

    current_user = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert current_user.status_code == 200
    assert current_user.json()["email"] == "customer@example.com"
    assert current_user.json()["role"] == "CUSTOMER"
    assert "hashed_password" not in current_user.json()


def test_oauth2_password_form_token_endpoint(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "oauth@example.com",
            "full_name": "OAuth Customer",
            "password": "a-secure-password",
        },
    )

    token_response = client.post(
        "/auth/token",
        data={"username": "oauth@example.com", "password": "a-secure-password"},
    )

    assert token_response.status_code == 200
    token = token_response.json()["access_token"]
    current_user = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert current_user.status_code == 200
    assert current_user.json()["email"] == "oauth@example.com"


def test_duplicate_registration_and_invalid_password_return_conflicts(
    client: TestClient,
) -> None:
    registration = {
        "email": "customer@example.com",
        "full_name": "Test Customer",
        "password": "a-secure-password",
    }
    assert client.post("/auth/register", json=registration).status_code == 201
    duplicate = client.post("/auth/register", json=registration)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "conflict"

    invalid_login = client.post(
        "/auth/login",
        json={"email": registration["email"], "password": "wrong-password"},
    )
    assert invalid_login.status_code == 401
    assert invalid_login.json()["code"] == "unauthorized"

    too_long_password = client.post(
        "/auth/register",
        json={
            "email": "long-password@example.com",
            "full_name": "Test Customer",
            "password": "é" * 37,
        },
    )
    assert too_long_password.status_code == 422
    assert too_long_password.json()["code"] == "validation_error"


def test_missing_invalid_and_expired_tokens_return_401(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert (
        client.get(
            "/auth/me", headers={"Authorization": "Bearer not-a-token"}
        ).status_code
        == 401
    )

    expired_token = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        get_settings().jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    response = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


def test_require_role_forbids_customer_from_admin_access() -> None:
    customer = User(
        id=1,
        email="customer@example.com",
        full_name="Test Customer",
        hashed_password="unused",
        role=UserRole.CUSTOMER,
    )
    admin_only = require_role(UserRole.ADMIN)

    with pytest.raises(HTTPException) as error:
        asyncio.run(admin_only(customer))
    assert error.value.status_code == 403
