import logging
import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

os.environ.setdefault("JWT_SECRET_KEY", "test-only-signing-key-with-32-bytes")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")

from app.core.config import Settings
from app.core.errors import BookingTransitionError
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware
from app.main import app, create_app


@pytest.fixture
def exception_client() -> Iterator[TestClient]:
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.add_middleware(RequestLoggingMiddleware)

    @test_app.get("/domain")
    def raise_domain_error() -> None:
        raise BookingTransitionError("The booking transition is invalid.")

    @test_app.get("/integrity")
    def raise_integrity_error() -> None:
        raise IntegrityError("INSERT INTO users", {}, Exception("duplicate email"))

    @test_app.get("/unexpected")
    def raise_unexpected_error() -> None:
        raise RuntimeError("sensitive internal details")

    @test_app.get("/validation/{value}")
    def validate_path_value(value: int) -> int:
        return value

    with TestClient(test_app, raise_server_exceptions=False) as client:
        yield client


def test_domain_errors_use_standard_error_response(
    exception_client: TestClient,
) -> None:
    response = exception_client.get("/domain")

    assert response.status_code == 409
    assert response.json() == {
        "detail": "The booking transition is invalid.",
        "code": "conflict",
    }


def test_integrity_errors_are_safe_conflicts(
    exception_client: TestClient,
) -> None:
    response = exception_client.get("/integrity")

    assert response.status_code == 409
    assert response.json() == {
        "detail": "The request conflicts with an existing resource.",
        "code": "conflict",
    }
    assert "duplicate email" not in response.text


def test_validation_errors_use_standard_error_response(
    exception_client: TestClient,
) -> None:
    response = exception_client.get("/validation/not-an-integer")

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert isinstance(response.json()["detail"], list)


def test_unexpected_errors_are_logged_and_sanitized(
    exception_client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    response = exception_client.get("/unexpected")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "An unexpected error occurred.",
        "code": "internal_error",
    }
    assert "sensitive internal details" not in response.text
    assert "Unhandled RuntimeError" in caplog.text
    assert (
        "Request completed method=GET path=/unexpected status_code=500"
        in caplog.text
    )


def test_request_logging_omits_query_values_and_authorization(
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert logging.getLogger("uvicorn.access").disabled

    test_app = FastAPI()
    test_app.add_middleware(RequestLoggingMiddleware)

    @test_app.get("/logged")
    def logged() -> dict[str, str]:
        return {"status": "ok"}

    caplog.set_level(logging.INFO, logger="app.core.logging")
    with TestClient(test_app) as client:
        response = client.get(
            "/logged?api_key=query-secret",
            headers={"Authorization": "Bearer header-secret"},
        )

    request_logs = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name == "app.core.logging"
    )
    assert response.status_code == 200
    assert "Request completed method=GET path=/logged status_code=200" in request_logs
    assert "duration_ms=" in request_logs
    assert "query-secret" not in request_logs
    assert "header-secret" not in request_logs


def test_cors_preflight_uses_comma_separated_environment_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "https://app.example, https://admin.example",
    )
    settings = Settings(_env_file=None, jwt_secret_key="a" * 32)

    with TestClient(create_app(settings)) as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "https://app.example",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://app.example"


def test_cors_is_disabled_when_no_origins_are_configured() -> None:
    settings = Settings(
        _env_file=None,
        jwt_secret_key="a" * 32,
        cors_origins="",
    )

    with TestClient(create_app(settings)) as client:
        response = client.options(
            "/health",
            headers={
                "Origin": "https://unconfigured.example",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_openapi_documents_oauth2_and_typed_operations() -> None:
    schema = app.openapi()
    password_flow = schema["components"]["securitySchemes"]["OAuth2PasswordBearer"]

    assert password_flow["type"] == "oauth2"
    assert password_flow["flows"]["password"]["tokenUrl"] == "/auth/token"
    auth_error = schema["paths"]["/bookings"]["get"]["responses"]["401"]
    assert (
        auth_error["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/ErrorResponse"
    )
    for path, path_item in schema["paths"].items():
        for method, operation in path_item.items():
            if "responses" not in operation:
                continue
            assert operation["tags"]
            assert operation["summary"]
            for code, response in operation["responses"].items():
                if not code.startswith("2"):
                    continue
                if code == "204":
                    assert "content" not in response
                else:
                    assert "application/json" in response["content"]

            expected_auth = (
                path.startswith("/bookings")
                or path.startswith("/admin/")
                or path.startswith("/users")
                or path == "/auth/me"
                or (path.startswith("/services") and method != "get")
            )
            assert bool(operation.get("security")) is expected_auth
