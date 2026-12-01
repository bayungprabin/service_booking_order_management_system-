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


def _authenticate_and_release_session(token: str, db: Session) -> UserRole:
    try:
        return get_current_user_from_token(token, db).role
    finally:
        db.rollback()


@router.websocket("/ws/admin/bookings")
async def admin_booking_events(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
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
        role = await run_in_threadpool(
            _authenticate_and_release_session, handshake.token, db
        )
    except HTTPException:
        await websocket.close(code=4401, reason="Authentication required")
        return

    if role is not UserRole.ADMIN:
        await websocket.close(code=4403, reason="Administrator role required")
        return

    booking_event_connections.connect(websocket)
    try:
        ready = BookingEventsReady()
        await websocket.send_json(ready.model_dump(mode="json"))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        booking_event_connections.disconnect(websocket)
