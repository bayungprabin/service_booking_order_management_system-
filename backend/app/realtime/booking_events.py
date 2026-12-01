import logging

from starlette.websockets import WebSocket, WebSocketDisconnect

from app.schemas.booking_events import BookingStatusChangedEvent

logger = logging.getLogger(__name__)


class BookingEventConnectionManager:
    def __init__(self) -> None:
        self._admin_connections: set[WebSocket] = set()
        self._customer_connections: dict[int, set[WebSocket]] = {}

    def connect_admin(self, websocket: WebSocket) -> None:
        self._admin_connections.add(websocket)

    def disconnect_admin(self, websocket: WebSocket) -> None:
        self._admin_connections.discard(websocket)

    def connect_customer(self, user_id: int, websocket: WebSocket) -> None:
        self._customer_connections.setdefault(user_id, set()).add(websocket)

    def disconnect_customer(self, user_id: int, websocket: WebSocket) -> None:
        connections = self._customer_connections.get(user_id)
        if connections is None:
            return
        connections.discard(websocket)
        if not connections:
            self._customer_connections.pop(user_id)

    async def broadcast_booking_update(
        self,
        user_id: int,
        event: BookingStatusChangedEvent,
    ) -> None:
        await self._broadcast(self._admin_connections, event)
        customer_connections = self._customer_connections.get(user_id)
        if customer_connections is not None:
            await self._broadcast(customer_connections, event)
            if not customer_connections:
                self._customer_connections.pop(user_id, None)

    async def _broadcast(
        self,
        connections: set[WebSocket],
        event: BookingStatusChangedEvent,
    ) -> None:
        message = event.model_dump(mode="json")
        for websocket in tuple(connections):
            try:
                await websocket.send_json(message)
            except (OSError, RuntimeError, WebSocketDisconnect):
                logger.debug("Removing disconnected booking WebSocket")
                connections.discard(websocket)


booking_event_connections = BookingEventConnectionManager()
