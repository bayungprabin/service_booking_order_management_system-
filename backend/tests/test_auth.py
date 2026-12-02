import asyncio
import hashlib
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "test-only-signing-key-with-32-bytes")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")

from app.core.config import get_settings
from app.api.v1.routes import auth as auth_routes
from app.db.base import Base
from app.db.session import get_db
from app.deps import require_role
from app.main import app
from app.models.enums import UserRole
from app.models.user import User


@pytest.fixture
def engine() -> Iterator[Engine]:
    test_engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_register_login_and_get_current_user(
    client: TestClient, engine: Engine
) -> None:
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
    refresh_cookie = login.cookies.get("refresh_token")
    assert refresh_cookie
    assert refresh_cookie not in login.json().values()
    set_cookie = login.headers["set-cookie"]
    assert "HttpOnly" in set_cookie
    assert "Path=/auth" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Max-Age=2592000" in set_cookie
    assert "Secure" not in set_cookie
    token_hash = hashlib.sha256(refresh_cookie.encode("utf-8")).hexdigest()
    with Session(engine) as db:
        stored_hash = db.scalar(text("SELECT token_hash FROM refresh_tokens"))
    assert stored_hash == token_hash
    assert stored_hash != refresh_cookie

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
    assert token_response.cookies.get("refresh_token")
    current_user = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert current_user.status_code == 200
    assert current_user.json()["email"] == "oauth@example.com"


def test_refresh_rotates_cookie_and_replay_revokes_the_family(
    client: TestClient,
) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "rotation@example.com",
            "full_name": "Rotation Customer",
            "password": "a-secure-password",
        },
    )
    login = client.post(
        "/auth/login",
        json={"email": "rotation@example.com", "password": "a-secure-password"},
    )
    old_refresh_token = login.cookies["refresh_token"]
    old_access_token = login.json()["access_token"]

    refreshed = client.post("/auth/refresh")

    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"] != old_access_token
    new_refresh_token = refreshed.cookies["refresh_token"]
    assert new_refresh_token != old_refresh_token
    assert new_refresh_token not in refreshed.json().values()
    assert "HttpOnly" in refreshed.headers["set-cookie"]
    assert client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
    ).status_code == 200

    client.cookies.set("refresh_token", old_refresh_token, path="/auth")
    replay = client.post("/auth/refresh")
    assert replay.status_code == 401

    client.cookies.set("refresh_token", new_refresh_token, path="/auth")
    assert client.post("/auth/refresh").status_code == 401


def test_invalid_and_expired_refresh_tokens_return_401(
    client: TestClient, engine: Engine
) -> None:
    missing = client.post("/auth/refresh")
    assert missing.status_code == 401
    client.cookies.set("refresh_token", "not-a-valid-token", path="/auth")
    invalid = client.post("/auth/refresh")
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "unauthorized"
    client.cookies.delete("refresh_token", path="/auth")

    client.post(
        "/auth/register",
        json={
            "email": "expired@example.com",
            "full_name": "Expired Customer",
            "password": "a-secure-password",
        },
    )
    login = client.post(
        "/auth/login",
        json={"email": "expired@example.com", "password": "a-secure-password"},
    )
    refresh_token = login.cookies["refresh_token"]
    token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    with Session(engine) as db:
        db.execute(
            text(
                "UPDATE refresh_tokens SET expires_at = :expires_at "
                "WHERE token_hash = :token_hash"
            ),
            {
                "expires_at": (
                    datetime.now(UTC) - timedelta(seconds=1)
                ).isoformat(),
                "token_hash": token_hash,
            },
        )
        db.commit()

    expired = client.post("/auth/refresh")
    assert expired.status_code == 401
    assert expired.json()["code"] == "unauthorized"


def test_logout_revokes_family_and_clears_cookie(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "logout@example.com",
            "full_name": "Logout Customer",
            "password": "a-secure-password",
        },
    )
    login = client.post(
        "/auth/login",
        json={"email": "logout@example.com", "password": "a-secure-password"},
    )
    refresh_token = login.cookies["refresh_token"]

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert "refresh_token=" in logout.headers["set-cookie"]
    assert "Max-Age=0" in logout.headers["set-cookie"]
    repeated_logout = client.post("/auth/logout")
    assert repeated_logout.status_code == 204
    assert "Max-Age=0" in repeated_logout.headers["set-cookie"]

    client.cookies.set("refresh_token", refresh_token, path="/auth")
    assert client.post("/auth/refresh").status_code == 401


def test_refresh_and_logout_reject_unconfigured_origin(
    client: TestClient,
) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "origin-check@example.com",
            "full_name": "Origin Customer",
            "password": "a-secure-password",
        },
    )
    client.post(
        "/auth/login",
        json={
            "email": "origin-check@example.com",
            "password": "a-secure-password",
        },
    )

    for path in ("/auth/refresh", "/auth/logout"):
        response = client.post(
            path, headers={"Origin": "https://attacker.example"}
        )
        assert response.status_code == 403

    assert client.post("/auth/refresh").status_code == 200


def test_refresh_accepts_configured_origin(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings().model_copy(
        update={"cors_origins": "https://frontend.example"}
    )
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    response = client.post(
        "/auth/refresh", headers={"Origin": "https://frontend.example"}
    )

    assert response.status_code == 401


def test_production_refresh_cookie_is_secure(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    production_settings = get_settings().model_copy(
        update={"environment": "production"}
    )
    monkeypatch.setattr(auth_routes, "get_settings", lambda: production_settings)
    client.post(
        "/auth/register",
        json={
            "email": "production-cookie@example.com",
            "full_name": "Production Customer",
            "password": "a-secure-password",
        },
    )

    login = client.post(
        "/auth/login",
        json={
            "email": "production-cookie@example.com",
            "password": "a-secure-password",
        },
    )

    assert login.status_code == 200
    assert "Secure" in login.headers["set-cookie"]
    assert "SameSite=none" in login.headers["set-cookie"]


def test_refresh_rejects_inactive_user_and_revokes_family(
    client: TestClient, engine: Engine
) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "inactive-refresh@example.com",
            "full_name": "Inactive Customer",
            "password": "a-secure-password",
        },
    )
    login = client.post(
        "/auth/login",
        json={
            "email": "inactive-refresh@example.com",
            "password": "a-secure-password",
        },
    )
    user_id = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    ).json()["id"]
    with Session(engine) as db:
        db.execute(
            text("UPDATE users SET is_active = false WHERE id = :user_id"),
            {"user_id": user_id},
        )
        db.commit()

    assert client.post("/auth/refresh").status_code == 401

    with Session(engine) as db:
        db.execute(
            text("UPDATE users SET is_active = true WHERE id = :user_id"),
            {"user_id": user_id},
        )
        db.commit()

    assert client.post("/auth/refresh").status_code == 401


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
