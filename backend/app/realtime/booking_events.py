import logging

from starlette.websockets import WebSocket, WebSocketDisconnect

from app.schemas.booking_events import BookingStatusChangedEvent

logger = logging.getLogger(__name__)


class BookingEventConnectionManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    def connect(self, websocket: WebSocket) -> None:
        self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def broadcast(self, event: BookingStatusChangedEvent) -> None:
        message = event.model_dump(mode="json")
        for websocket in tuple(self._connections):
            try:
                await websocket.send_json(message)
            except (OSError, RuntimeError, WebSocketDisconnect):
                logger.debug("Removing disconnected admin booking WebSocket")
                self.disconnect(websocket)


booking_event_connections = BookingEventConnectionManager()
