import asyncio

from fastapi import APIRouter, Depends, HTTPException, WebSocket
from pydantic import ValidationError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketDisconnect

from app.db.session import get_db
from app.deps import get_current_user_from_token
from app.models.enums import UserRole
from app.realtime.booking_events import booking_event_connections
from app.schemas.booking_events import BookingEventsHandshake, BookingEventsReady

router = APIRouter()
WEBSOCKET_AUTH_TIMEOUT_SECONDS = 10


def _authenticate_and_release_session(
    token: str,
    db: Session,
) -> tuple[int, UserRole]:
    try:
        user = get_current_user_from_token(token, db)
        return user.id, user.role
    finally:
        db.rollback()


async def _authenticate_websocket(
    websocket: WebSocket,
    db: Session,
) -> tuple[int, UserRole] | None:
    await websocket.accept()
    try:
        handshake_data = await asyncio.wait_for(
            websocket.receive_json(),
            timeout=WEBSOCKET_AUTH_TIMEOUT_SECONDS,
        )
    except WebSocketDisconnect:
        return
    except asyncio.TimeoutError:
        await websocket.close(code=4401, reason="Authentication required")
        return
    except (TypeError, ValueError):
        await websocket.close(code=4401, reason="Authentication required")
        return

    try:
        handshake = BookingEventsHandshake.model_validate(handshake_data)
    except ValidationError:
        await websocket.close(code=4401, reason="Authentication required")
        return

    try:
        user_context = await run_in_threadpool(
            _authenticate_and_release_session, handshake.token, db
        )
    except HTTPException:
        await websocket.close(code=4401, reason="Authentication required")
        return None
    return user_context


async def _stream_booking_events(
    websocket: WebSocket,
    customer_id: int | None = None,
) -> None:
    if customer_id is None:
        booking_event_connections.connect_admin(websocket)
    else:
        booking_event_connections.connect_customer(customer_id, websocket)
    try:
        ready = BookingEventsReady()
        await websocket.send_json(ready.model_dump(mode="json"))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if customer_id is None:
            booking_event_connections.disconnect_admin(websocket)
        else:
            booking_event_connections.disconnect_customer(customer_id, websocket)


@router.websocket("/ws/admin/bookings")
async def admin_booking_events(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    user_context = await _authenticate_websocket(websocket, db)
    if user_context is None:
        return
    _, role = user_context
    if role is not UserRole.ADMIN:
        await websocket.close(code=4403, reason="Administrator role required")
        return

    await _stream_booking_events(websocket)


@router.websocket("/ws/customer/bookings")
async def customer_booking_events(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    user_context = await _authenticate_websocket(websocket, db)
    if user_context is None:
        return
    user_id, role = user_context
    if role is not UserRole.CUSTOMER:
        await websocket.close(code=4403, reason="Customer role required")
        return

    await _stream_booking_events(websocket, customer_id=user_id)
