import os
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "test-only-signing-key-with-32-bytes")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.booking import Booking
from app.models.enums import BookingStatus, UserRole
from app.models.service import Service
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


@pytest.fixture
def identities(engine: Engine) -> dict[str, tuple[int, str]]:
    users = [
        User(
            email="booking-customer@example.com",
            full_name="Booking Customer",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.CUSTOMER,
        ),
        User(
            email="other-customer@example.com",
            full_name="Other Customer",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.CUSTOMER,
        ),
        User(
            email="booking-admin@example.com",
            full_name="Booking Admin",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.ADMIN,
        ),
    ]
    with Session(engine) as db:
        db.add_all(users)
        db.commit()
        for user in users:
            db.refresh(user)
        return {
            user.full_name: (user.id, create_access_token(user.id)) for user in users
        }


@pytest.fixture
def service_id(engine: Engine) -> int:
    service = Service(
        name="Booking Service",
        price=50,
        duration_minutes=60,
        is_active=True,
    )
    with Session(engine) as db:
        db.add(service)
        db.commit()
        db.refresh(service)
        return service.id


def headers(identity: tuple[int, str]) -> dict[str, str]:
    return {"Authorization": f"Bearer {identity[1]}"}


def create_booking(
    engine: Engine,
    user_id: int,
    service_id: int,
    *,
    booking_date: date | None = None,
    start_time: time = time(12),
    status: BookingStatus = BookingStatus.PENDING,
) -> Booking:
    booking = Booking(
        user_id=user_id,
        service_id=service_id,
        booking_date=booking_date or date.today() + timedelta(days=1),
        start_time=start_time,
        status=status,
    )
    with Session(engine) as db:
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return booking


def test_customer_booking_access_and_ownership(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
) -> None:
    customer = identities["Booking Customer"]
    other_customer = identities["Other Customer"]
    admin = identities["Booking Admin"]

    payload = {
        "service_id": service_id,
        "booking_date": (date.today() + timedelta(days=1)).isoformat(),
        "start_time": "12:00:00",
        "notes": "Please call on arrival",
    }
    assert client.post("/bookings", json=payload).status_code == 401
    forbidden = client.post("/bookings", headers=headers(admin), json=payload)
    assert forbidden.status_code == 403

    created = client.post("/bookings", headers=headers(customer), json=payload)
    assert created.status_code == 201
    assert created.json()["status"] == "PENDING"
    assert created.json()["service_name"] == "Booking Service"
    assert created.json()["notes"] == "Please call on arrival"
    assert "hashed_password" not in created.json()

    own_list = client.get(
        "/bookings",
        headers=headers(customer),
        params={
            "page": 1,
            "size": 100,
            "sort_by": "booking_date",
            "sort_order": "asc",
        },
    )
    assert own_list.status_code == 200
    assert own_list.json()["total"] == 1
    assert own_list.json()["items"][0]["id"] == created.json()["id"]
    assert own_list.json()["items"][0]["service_name"] == "Booking Service"
    assert own_list.json()["page"] == 1
    assert own_list.json()["size"] == 100

    own_detail = client.get(
        f"/bookings/{created.json()['id']}", headers=headers(customer)
    )
    assert own_detail.status_code == 200
    assert own_detail.json()["user_id"] == customer[0]
    assert "customer_full_name" not in own_detail.json()
    assert "customer_full_name" not in own_list.json()["items"][0]
    assert client.get("/bookings", headers=headers(other_customer)).json()["total"] == 0
    hidden = client.get(
        f"/bookings/{created.json()['id']}", headers=headers(other_customer)
    )
    assert hidden.status_code == 404
    assert hidden.json()["code"] == "not_found"
    cannot_cancel = client.post(
        f"/bookings/{created.json()['id']}/cancel", headers=headers(other_customer)
    )
    assert cannot_cancel.status_code == 404

    confirmed = create_booking(
        engine,
        customer[0],
        service_id,
        start_time=time(13),
        status=BookingStatus.CONFIRMED,
    )
    later = create_booking(
        engine,
        customer[0],
        service_id,
        start_time=time(14),
    )
    filtered = client.get(
        "/bookings",
        headers=headers(customer),
        params={"status": "CONFIRMED"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == confirmed.id
    sorted_bookings = client.get(
        "/bookings",
        headers=headers(customer),
        params={"sort_by": "start_time", "sort_order": "desc"},
    )
    assert sorted_bookings.status_code == 200
    assert sorted_bookings.json()["items"][0]["id"] == later.id


def test_booking_requires_active_service_and_future_start(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
) -> None:
    customer = identities["Booking Customer"]
    future_payload = {
        "service_id": service_id,
        "booking_date": (date.today() + timedelta(days=1)).isoformat(),
        "start_time": "12:00:00",
    }
    assert client.post(
        "/bookings",
        headers=headers(customer),
        json={**future_payload, "booking_date": (date.today() - timedelta(days=1)).isoformat()},
    ).status_code == 422
    assert client.post(
        "/bookings",
        headers=headers(customer),
        json={
            **future_payload,
            "booking_date": date.today().isoformat(),
            "start_time": "00:00:00",
        },
    ).status_code == 422

    inactive_service = Service(
        name="Inactive Service",
        price=20,
        duration_minutes=30,
        is_active=False,
    )
    with Session(engine) as db:
        db.add(inactive_service)
        db.commit()
        db.refresh(inactive_service)
    inactive = client.post(
        "/bookings",
        headers=headers(customer),
        json={**future_payload, "service_id": inactive_service.id},
    )
    assert inactive.status_code == 404
    assert inactive.json()["code"] == "not_found"


def test_slot_capacity_counts_only_active_bookings(
    engine: Engine,
    client: TestClient,
    identities: dict[str, tuple[int, str]],
    service_id: int,
) -> None:
    customer = identities["Booking Customer"]
    date_value = (date.today() + timedelta(days=2)).isoformat()
    payload = {
        "service_id": service_id,
        "booking_date": date_value,
        "start_time": "12:00:00",
    }
    create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date.fromisoformat(date_value),
        status=BookingStatus.CANCELLED,
    )
    create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date.fromisoformat(date_value),
        start_time=time(12, 30),
        status=BookingStatus.COMPLETED,
    )
    accepted = [
        client.post("/bookings", headers=headers(customer), json=payload)
        for _ in range(3)
    ]
    assert [response.status_code for response in accepted] == [201, 201, 201]

    full = client.post("/bookings", headers=headers(customer), json=payload)
    assert full.status_code == 409
    assert full.json()["code"] == "conflict"
    different_time = client.post(
        "/bookings",
        headers=headers(customer),
        json={**payload, "start_time": "12:30:00"},
    )
    assert different_time.status_code == 201
    different_service = Service(
        name="Another Service",
        price=70,
        duration_minutes=45,
        is_active=True,
    )
    with Session(engine) as db:
        db.add(different_service)
        db.commit()
        db.refresh(different_service)
    other_slot = client.post(
        "/bookings",
        headers=headers(customer),
        json={**payload, "service_id": different_service.id},
    )
    assert other_slot.status_code == 201


def test_booking_policy_is_configurable_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import Settings

    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 32)
    monkeypatch.setenv("MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT", "5")
    monkeypatch.setenv("CANCELLATION_MIN_HOURS_BEFORE_START", "4")
    settings = Settings(_env_file=None)

    assert settings.max_bookings_per_service_per_time_slot == 5
    assert settings.cancellation_min_hours_before_start == 4


def test_customer_cancel_cutoff_is_strictly_greater_than_configured_hours(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import booking as booking_service

    fixed_now = datetime(2030, 1, 1, 10, 0)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:
            return fixed_now

    monkeypatch.setattr(booking_service, "datetime", FrozenDateTime)
    customer = identities["Booking Customer"]
    exact_cutoff = create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date(2030, 1, 1),
        start_time=time(12),
    )
    too_late = client.post(
        f"/bookings/{exact_cutoff.id}/cancel", headers=headers(customer)
    )
    assert too_late.status_code == 409
    assert too_late.json()["code"] == "conflict"

    eligible = create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date(2030, 1, 1),
        start_time=time(12, 0, 1),
    )
    cancelled = client.post(
        f"/bookings/{eligible.id}/cancel", headers=headers(customer)
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    confirmed = create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date(2030, 1, 1),
        start_time=time(13),
        status=BookingStatus.CONFIRMED,
    )
    confirmed_cancel = client.post(
        f"/bookings/{confirmed.id}/cancel", headers=headers(customer)
    )
    assert confirmed_cancel.status_code == 200
    assert confirmed_cancel.json()["status"] == "CANCELLED"

    in_progress = create_booking(
        engine,
        customer[0],
        service_id,
        booking_date=date(2030, 1, 1),
        start_time=time(14),
        status=BookingStatus.IN_PROGRESS,
    )
    in_progress_cancel = client.post(
        f"/bookings/{in_progress.id}/cancel", headers=headers(customer)
    )
    assert in_progress_cancel.status_code == 409


@pytest.mark.parametrize(
    ("source", "target", "expected_status"),
    [
        (source, target, 200 if target in allowed else 409)
        for source, allowed in {
            BookingStatus.PENDING: {
                BookingStatus.CONFIRMED,
                BookingStatus.CANCELLED,
            },
            BookingStatus.CONFIRMED: {
                BookingStatus.IN_PROGRESS,
                BookingStatus.CANCELLED,
            },
            BookingStatus.IN_PROGRESS: {BookingStatus.COMPLETED},
            BookingStatus.COMPLETED: set(),
            BookingStatus.CANCELLED: set(),
        }.items()
        for target in BookingStatus
    ],
)
def test_admin_status_transition_matrix(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
    source: BookingStatus,
    target: BookingStatus,
    expected_status: int,
) -> None:
    booking = create_booking(
        engine,
        identities["Booking Customer"][0],
        service_id,
        status=source,
    )
    response = client.patch(
        f"/admin/bookings/{booking.id}/status",
        headers=headers(identities["Booking Admin"]),
        json={"status": target.value},
    )
    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json()["status"] == target.value
        assert response.json()["customer_full_name"] == "Booking Customer"
        assert response.json()["service_name"] == "Booking Service"
    else:
        assert response.json()["code"] == "conflict"
        detail = client.get(
            f"/admin/bookings/{booking.id}",
            headers=headers(identities["Booking Admin"]),
        )
        assert detail.json()["status"] == source.value
        assert detail.json()["customer_full_name"] == "Booking Customer"


def test_admin_booking_filters_sort_and_pagination(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
) -> None:
    customer_id = identities["Booking Customer"][0]
    admin_headers = headers(identities["Booking Admin"])
    tomorrow = date.today() + timedelta(days=1)
    day_after = tomorrow + timedelta(days=1)
    create_booking(
        engine,
        customer_id,
        service_id,
        booking_date=tomorrow,
        start_time=time(15),
        status=BookingStatus.CONFIRMED,
    )
    create_booking(
        engine,
        customer_id,
        service_id,
        booking_date=tomorrow,
        start_time=time(9),
        status=BookingStatus.PENDING,
    )
    create_booking(
        engine,
        customer_id,
        service_id,
        booking_date=day_after,
        start_time=time(10),
        status=BookingStatus.PENDING,
    )

    filtered = client.get(
        "/admin/bookings",
        headers=admin_headers,
        params={
            "status": "PENDING",
            "date_from": tomorrow.isoformat(),
            "date_to": tomorrow.isoformat(),
            "sort_by": "start_time",
            "sort_order": "asc",
            "page": 1,
            "size": 1,
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["page"] == 1
    assert filtered.json()["size"] == 1
    assert filtered.json()["items"][0]["start_time"] == "09:00:00"
    assert filtered.json()["items"][0]["service_name"] == "Booking Service"
    assert filtered.json()["items"][0]["customer_full_name"] == "Booking Customer"

    descending = client.get(
        "/admin/bookings",
        headers=admin_headers,
        params={
            "date_from": tomorrow.isoformat(),
            "date_to": day_after.isoformat(),
            "sort_by": "booking_date",
            "sort_order": "desc",
            "page": 1,
            "size": 2,
        },
    )
    assert descending.status_code == 200
    assert descending.json()["total"] == 3
    assert descending.json()["items"][0]["booking_date"] == day_after.isoformat()
    assert len(descending.json()["items"]) == 2
    invalid_range = client.get(
        "/admin/bookings",
        headers=admin_headers,
        params={"date_from": day_after.isoformat(), "date_to": tomorrow.isoformat()},
    )
    assert invalid_range.status_code == 422


def test_booking_list_query_count_does_not_grow_with_result_size(
    client: TestClient,
    engine: Engine,
    identities: dict[str, tuple[int, str]],
    service_id: int,
) -> None:
    customer_id, token = identities["Booking Customer"]
    for offset in range(8):
        create_booking(
            engine,
            customer_id,
            service_id,
            start_time=time(10 + offset),
        )

    statements: list[str] = []

    def count_query(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", count_query)
    try:
        response = client.get("/bookings", headers=headers((customer_id, token)))
    finally:
        event.remove(engine, "before_cursor_execute", count_query)

    assert response.status_code == 200
    assert len(response.json()["items"]) == 8
    assert len(statements) == 3


def test_admin_booking_access_and_admin_user_list(
    client: TestClient,
    identities: dict[str, tuple[int, str]],
) -> None:
    assert client.get("/admin/bookings").status_code == 401
    assert client.get("/users").status_code == 401

    customer_headers = headers(identities["Booking Customer"])
    assert client.get("/admin/bookings", headers=customer_headers).status_code == 403
    assert client.get("/users", headers=customer_headers).status_code == 403

    admin_response = client.get(
        "/users",
        headers=headers(identities["Booking Admin"]),
        params={"page": 1, "size": 2},
    )
    assert admin_response.status_code == 200
    assert admin_response.json()["total"] == 3
    assert admin_response.json()["page"] == 1
    assert admin_response.json()["size"] == 2
    assert len(admin_response.json()["items"]) == 2
    assert all("hashed_password" not in user for user in admin_response.json()["items"])

    filtered = client.get(
        "/users",
        headers=headers(identities["Booking Admin"]),
        params={
            "role": "CUSTOMER",
            "search": "other-customer",
            "sort_by": "email",
            "sort_order": "desc",
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["email"] == "other-customer@example.com"
