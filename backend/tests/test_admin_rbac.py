from typing import Any

import pytest
from fastapi.testclient import TestClient


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


ADMIN_ROUTE_CASES: list[tuple[str, str, dict[str, Any] | None, int]] = [
    ("GET", "/admin/bookings", None, 200),
    ("GET", "/admin/bookings/999999", None, 404),
    (
        "PATCH",
        "/admin/bookings/999999/status",
        {"status": "CONFIRMED"},
        404,
    ),
    ("GET", "/users", None, 200),
    (
        "POST",
        "/services",
        {
            "name": "RBAC Test Service",
            "description": "Created by an admin",
            "price": "25.00",
            "duration_minutes": 30,
            "is_active": True,
        },
        201,
    ),
    ("PATCH", "/services/999999", {"name": "Missing Service"}, 404),
    ("PATCH", "/services/999999/price", {"price": "30.00"}, 404),
    (
        "PATCH",
        "/services/999999/availability",
        {"is_active": False},
        404,
    ),
    ("DELETE", "/services/999999", None, 404),
]


@pytest.mark.parametrize(
    ("method", "path", "payload", "expected_admin_status"),
    ADMIN_ROUTE_CASES,
)
def test_admin_routes_reject_anonymous_and_customer(
    client: TestClient,
    customer_token: str,
    admin_token: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
    expected_admin_status: int,
) -> None:
    options = {"json": payload} if payload is not None else {}

    anonymous = getattr(client, method.lower())(path, **options)
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == "unauthorized"

    customer = getattr(client, method.lower())(
        path,
        headers=auth_header(customer_token),
        **options,
    )
    assert customer.status_code == 403
    assert customer.json()["code"] == "forbidden"

    admin = getattr(client, method.lower())(
        path,
        headers=auth_header(admin_token),
        **options,
    )
    assert admin.status_code == expected_admin_status
