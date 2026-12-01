import asyncio
from datetime import date, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.api.v1.routes import admin_booking_events as admin_booking_events_route
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import app
from app.models.booking import Booking
from app.models.enums import BookingStatus, UserRole
from app.models.service import Service
from app.models.user import User
from app.realtime.booking_events import BookingEventConnectionManager
from app.schemas.booking_events import BookingStatusChangedEvent

WEBSOCKET_PATH = "/ws/admin/bookings"
CUSTOMER_WEBSOCKET_PATH = "/ws/customer/bookings"


class RecordingWebSocket:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []

    async def send_json(self, message: dict[str, object]) -> None:
        self.messages.append(message)


@pytest.fixture
def service_id(engine: Engine) -> int:
    with Session(engine) as db:
        service = Service(
            name="Booking Events Service",
            price=50,
            duration_minutes=60,
            is_active=True,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
        return service.id


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_booking(
    engine: Engine,
    service_id: int,
    *,
    status: BookingStatus = BookingStatus.PENDING,
) -> int:
    with Session(engine) as db:
        customer = db.scalar(
            select(User).where(User.email == "rbac-customer@example.com")
        )
        assert customer is not None
        booking = Booking(
            user_id=customer.id,
            service_id=service_id,
            booking_date=date.today() + timedelta(days=1),
            start_time=time(12),
            status=status,
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return booking.id


@pytest.mark.parametrize(
    "handshake",
    [
        {},
        {"token": "not-a-valid-token"},
    ],
)
def test_admin_booking_websocket_rejects_missing_or_invalid_token(
    client: TestClient,
    handshake: dict[str, str],
) -> None:
    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json(handshake)
        with pytest.raises(WebSocketDisconnect) as disconnect:
            websocket.receive_json()

    assert disconnect.value.code == 4401


def test_admin_booking_websocket_rejects_customer(
    client: TestClient,
    customer_token: str,
) -> None:
    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": customer_token})
        with pytest.raises(WebSocketDisconnect) as disconnect:
            websocket.receive_json()

    assert disconnect.value.code == 4403


def test_admin_booking_websocket_accepts_active_admin(
    client: TestClient,
    admin_token: str,
) -> None:
    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": admin_token})
        assert websocket.receive_json() == {"type": "connection.ready"}


def test_customer_booking_websocket_accepts_active_customer(
    client: TestClient,
    customer_token: str,
) -> None:
    with client.websocket_connect(CUSTOMER_WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": customer_token})
        assert websocket.receive_json() == {"type": "connection.ready"}


def test_customer_booking_websocket_rejects_admin(
    client: TestClient,
    admin_token: str,
) -> None:
    with client.websocket_connect(CUSTOMER_WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": admin_token})
        with pytest.raises(WebSocketDisconnect) as disconnect:
            websocket.receive_json()

    assert disconnect.value.code == 4403


def test_admin_booking_websocket_releases_authentication_session(
    client: TestClient,
    admin_token: str,
) -> None:
    db_dependency = app.dependency_overrides[get_db]
    sessions: list[Session] = []

    def capture_db_session():
        for db in db_dependency():
            sessions.append(db)
            yield db

    app.dependency_overrides[get_db] = capture_db_session
    try:
        with client.websocket_connect(WEBSOCKET_PATH) as websocket:
            websocket.send_json({"token": admin_token})
            assert websocket.receive_json() == {"type": "connection.ready"}
            assert len(sessions) == 1
            assert not sessions[0].in_transaction()
    finally:
        app.dependency_overrides[get_db] = db_dependency


def test_admin_booking_websocket_closes_idle_authentication(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        admin_booking_events_route,
        "WEBSOCKET_AUTH_TIMEOUT_SECONDS",
        0.01,
    )
    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        with pytest.raises(WebSocketDisconnect) as disconnect:
            websocket.receive_json()

    assert disconnect.value.code == 4401


def test_admin_booking_websocket_rejects_inactive_admin(
    client: TestClient,
    engine: Engine,
) -> None:
    with Session(engine) as db:
        inactive_admin = User(
            email="inactive-admin@example.com",
            full_name="Inactive Admin",
            hashed_password=hash_password("a-secure-password"),
            role=UserRole.ADMIN,
            is_active=False,
        )
        db.add(inactive_admin)
        db.commit()
        db.refresh(inactive_admin)
        token = create_access_token(inactive_admin.id)

    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": token})
        with pytest.raises(WebSocketDisconnect) as disconnect:
            websocket.receive_json()

    assert disconnect.value.code == 4401


def test_customer_cancellation_broadcasts_committed_status(
    client: TestClient,
    engine: Engine,
    customer_token: str,
    admin_token: str,
    service_id: int,
) -> None:
    booking_id = create_booking(engine, service_id)

    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": admin_token})
        assert websocket.receive_json() == {"type": "connection.ready"}

        response = client.post(
            f"/bookings/{booking_id}/cancel",
            headers=headers(customer_token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == BookingStatus.CANCELLED.value
        with Session(engine) as db:
            committed_booking = db.get(Booking, booking_id)
            assert committed_booking is not None
            assert committed_booking.status is BookingStatus.CANCELLED

        assert websocket.receive_json() == {
            "type": "booking.updated",
            "booking_id": booking_id,
            "status": BookingStatus.CANCELLED.value,
        }


def test_admin_status_change_broadcasts_committed_status(
    client: TestClient,
    engine: Engine,
    customer_token: str,
    admin_token: str,
    service_id: int,
) -> None:
    booking_id = create_booking(engine, service_id)

    with client.websocket_connect(WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": admin_token})
        assert websocket.receive_json() == {"type": "connection.ready"}

        response = client.patch(
            f"/admin/bookings/{booking_id}/status",
            headers=headers(admin_token),
            json={"status": BookingStatus.CONFIRMED.value},
        )

        assert response.status_code == 200
        assert response.json()["status"] == BookingStatus.CONFIRMED.value
        with Session(engine) as db:
            committed_booking = db.get(Booking, booking_id)
            assert committed_booking is not None
            assert committed_booking.status is BookingStatus.CONFIRMED

        assert websocket.receive_json() == {
            "type": "booking.updated",
            "booking_id": booking_id,
            "status": BookingStatus.CONFIRMED.value,
        }


def test_admin_status_change_broadcasts_to_booking_customer(
    client: TestClient,
    engine: Engine,
    customer_token: str,
    admin_token: str,
    service_id: int,
) -> None:
    booking_id = create_booking(engine, service_id)

    with client.websocket_connect(CUSTOMER_WEBSOCKET_PATH) as websocket:
        websocket.send_json({"token": customer_token})
        assert websocket.receive_json() == {"type": "connection.ready"}

        response = client.patch(
            f"/admin/bookings/{booking_id}/status",
            headers=headers(admin_token),
            json={"status": BookingStatus.CONFIRMED.value},
        )

        assert response.status_code == 200
        assert websocket.receive_json() == {
            "type": "booking.updated",
            "booking_id": booking_id,
            "status": BookingStatus.CONFIRMED.value,
        }


def test_customer_booking_updates_are_scoped_to_owner() -> None:
    manager = BookingEventConnectionManager()
    owner = RecordingWebSocket()
    other_customer = RecordingWebSocket()
    event = BookingStatusChangedEvent(
        booking_id=15,
        status=BookingStatus.CONFIRMED,
    )
    manager.connect_customer(1, owner)
    manager.connect_customer(2, other_customer)

    asyncio.run(manager.broadcast_booking_update(1, event))

    assert owner.messages == [event.model_dump(mode="json")]
    assert other_customer.messages == []
