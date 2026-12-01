import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "test-only-signing-key-with-32-bytes")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")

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
    app.dependency_overrides.clear()


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_users(engine: Engine) -> tuple[str, str]:
    customer = User(
        email="customer@example.com",
        full_name="Customer",
        hashed_password=hash_password("a-secure-password"),
        role=UserRole.CUSTOMER,
    )
    admin = User(
        email="admin@example.com",
        full_name="Admin",
        hashed_password=hash_password("a-secure-password"),
        role=UserRole.ADMIN,
    )
    with Session(engine) as db:
        db.add_all([customer, admin])
        db.commit()
        db.refresh(customer)
        db.refresh(admin)
        return create_access_token(customer.id), create_access_token(admin.id)


def test_public_list_and_detail_are_active_only_and_public(
    client: TestClient, engine: Engine
) -> None:
    customer_token, admin_token = create_users(engine)
    headers = auth_header(admin_token)

    active = client.post(
        "/services",
        headers=headers,
        json={
            "name": "Deep Cleaning",
            "description": "Home cleaning",
            "price": "75.50",
            "duration_minutes": 90,
            "is_active": True,
        },
    )
    inactive = client.post(
        "/services",
        headers=headers,
        json={
            "name": "Archived Service",
            "price": "20.00",
            "duration_minutes": 30,
            "is_active": False,
        },
    )
    assert active.status_code == 201
    assert inactive.status_code == 201

    public_list = client.get("/services")
    assert public_list.status_code == 200
    assert public_list.json()["total"] == 1
    assert [item["name"] for item in public_list.json()["items"]] == ["Deep Cleaning"]

    customer_list = client.get(
        "/services", headers=auth_header(customer_token)
    )
    assert customer_list.status_code == 200
    assert customer_list.json()["total"] == 1
    public_detail = client.get(f"/services/{active.json()['id']}")
    assert public_detail.status_code == 200
    customer_detail = client.get(
        f"/services/{active.json()['id']}",
        headers=auth_header(customer_token),
    )
    assert customer_detail.status_code == 200
    missing = client.get(f"/services/{inactive.json()['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"


def test_admin_crud_price_availability_and_soft_delete(
    client: TestClient, engine: Engine
) -> None:
    customer_token, admin_token = create_users(engine)
    admin_headers = auth_header(admin_token)
    customer_headers = auth_header(customer_token)

    payload = {
        "name": "Electrical Repair",
        "description": "Repairs",
        "price": "120.00",
        "duration_minutes": 60,
        "is_active": True,
    }
    assert client.post("/services", json=payload).status_code == 401
    forbidden = client.post("/services", headers=customer_headers, json=payload)
    assert forbidden.status_code == 403

    created = client.post("/services", headers=admin_headers, json=payload)
    assert created.status_code == 201
    service_id = created.json()["id"]

    updated = client.patch(
        f"/services/{service_id}",
        headers=admin_headers,
        json={"name": "Electrical Inspection", "duration_minutes": 75},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Electrical Inspection"
    assert updated.json()["duration_minutes"] == 75

    mutations = [
        ("patch", f"/services/{service_id}", {"name": "Unauthorized Update"}),
        ("patch", f"/services/{service_id}/price", {"price": "130.00"}),
        (
            "patch",
            f"/services/{service_id}/availability",
            {"is_active": False},
        ),
        ("delete", f"/services/{service_id}", None),
    ]
    for method, url, payload in mutations:
        for request_headers, expected_status in (
            (None, 401),
            (customer_headers, 403),
        ):
            request_options = {}
            if request_headers is not None:
                request_options["headers"] = request_headers
            if payload is not None:
                request_options["json"] = payload
            response = getattr(client, method)(url, **request_options)
            assert response.status_code == expected_status

    priced = client.patch(
        f"/services/{service_id}/price",
        headers=admin_headers,
        json={"price": "149.99"},
    )
    assert priced.status_code == 200
    assert priced.json()["price"] == "149.99"

    unavailable = client.patch(
        f"/services/{service_id}/availability",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert unavailable.status_code == 200
    assert unavailable.json()["is_active"] is False
    restored = client.patch(
        f"/services/{service_id}/availability",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True

    empty_update = client.patch(
        f"/services/{service_id}", headers=admin_headers, json={}
    )
    assert empty_update.status_code == 422
    null_name = client.patch(
        f"/services/{service_id}", headers=admin_headers, json={"name": None}
    )
    assert null_name.status_code == 422

    deleted = client.delete(f"/services/{service_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/services/{service_id}").status_code == 404
    assert client.get("/services").json()["total"] == 0


def test_search_price_bounds_sorting_and_pagination(
    client: TestClient, engine: Engine
) -> None:
    _customer_token, admin_token = create_users(engine)
    headers = auth_header(admin_token)
    for payload in [
        {"name": "Basic Cleanup", "price": "50.00", "duration_minutes": 30},
        {"name": "Premium Cleanup", "price": "100.00", "duration_minutes": 60},
        {"name": "Garden Care", "price": "80.00", "duration_minutes": 45},
        {
            "name": "Inactive Cleanup",
            "price": "40.00",
            "duration_minutes": 30,
            "is_active": False,
        },
    ]:
        response = client.post("/services", headers=headers, json=payload)
        assert response.status_code == 201

    searched = client.get(
        "/services",
        params={"search": "CLEAN", "sort_by": "price", "sort_order": "asc"},
    )
    assert searched.status_code == 200
    assert searched.json()["total"] == 2
    assert [item["name"] for item in searched.json()["items"]] == [
        "Basic Cleanup",
        "Premium Cleanup",
    ]

    literal_wildcard = client.get("/services", params={"search": "%"})
    assert literal_wildcard.status_code == 200
    assert literal_wildcard.json()["total"] == 0

    bounded = client.get(
        "/services",
        params={
            "min_price": "60",
            "max_price": "90",
            "sort_by": "name",
            "sort_order": "asc",
        },
    )
    assert bounded.status_code == 200
    assert bounded.json()["total"] == 1
    assert bounded.json()["items"][0]["name"] == "Garden Care"

    invalid_bounds = client.get(
        "/services", params={"min_price": "100", "max_price": "50"}
    )
    assert invalid_bounds.status_code == 422

    paged = client.get(
        "/services",
        params={"sort_by": "name", "sort_order": "asc", "page": 1, "size": 1},
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert paged.json()["page"] == 1
    assert paged.json()["size"] == 1
    assert len(paged.json()["items"]) == 1
    second_page = client.get(
        "/services",
        params={"sort_by": "name", "sort_order": "asc", "page": 2, "size": 1},
    )
    assert second_page.status_code == 200
    assert second_page.json()["page"] == 2
    assert second_page.json()["total"] == 3
    assert second_page.json()["items"][0]["name"] == "Garden Care"
