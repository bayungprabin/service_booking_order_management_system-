import { adminBookingEventsUrl, getAccessToken } from "@/lib/api";
import { bookingStatuses } from "@/lib/format";
import type {
  AdminBookingEventsMessage,
  BookingStatusChangedEvent,
} from "@/lib/types";

export type AdminBookingConnectionState =
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected";

interface SubscriptionCallbacks {
  onEvent: (event: BookingStatusChangedEvent) => void;
  onReady: () => void;
  onConnectionStateChange: (state: AdminBookingConnectionState) => void;
}

const INITIAL_RECONNECT_DELAY_MS = 1_000;
const MAX_RECONNECT_DELAY_MS = 30_000;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parseAdminBookingEventsMessage(
  value: unknown,
): AdminBookingEventsMessage | null {
  if (!isRecord(value)) return null;

  if (
    value.type === "connection.ready" &&
    Object.keys(value).length === 1
  ) {
    return { type: "connection.ready" };
  }

  const bookingId = value.booking_id;
  const status = bookingStatuses.find((candidate) => candidate === value.status);
  if (
    value.type !== "booking.updated" ||
    Object.keys(value).length !== 3 ||
    typeof bookingId !== "number" ||
    !Number.isSafeInteger(bookingId) ||
    bookingId < 1 ||
    status === undefined
  ) {
    return null;
  }

  return {
    type: "booking.updated",
    booking_id: bookingId,
    status,
  };
}

export function subscribeToAdminBookingEvents(
  callbacks: SubscriptionCallbacks,
): () => void {
  let stopped = false;
  let hasConnected = false;
  let reconnectAttempt = 0;
  let socket: WebSocket | null = null;
  let retryTimer: number | null = null;

  const reconnect = () => {
    if (stopped) return;
    callbacks.onConnectionStateChange("reconnecting");
    const delay = Math.min(
      INITIAL_RECONNECT_DELAY_MS * 2 ** reconnectAttempt,
      MAX_RECONNECT_DELAY_MS,
    );
    reconnectAttempt = Math.min(reconnectAttempt + 1, 6);
    retryTimer = window.setTimeout(connect, delay);
  };

  const connect = () => {
    if (stopped) return;
    const token = getAccessToken();
    const url = adminBookingEventsUrl();
    if (!token || !url) {
      callbacks.onConnectionStateChange("disconnected");
      return;
    }

    callbacks.onConnectionStateChange(
      hasConnected ? "reconnecting" : "connecting",
    );
    const connection = new WebSocket(url);
    socket = connection;

    connection.onopen = () => {
      if (stopped || socket !== connection) return;
      connection.send(JSON.stringify({ token }));
    };

    connection.onmessage = (message: MessageEvent<string>) => {
      if (stopped || socket !== connection) return;
      let payload: unknown;
      try {
        payload = JSON.parse(message.data) as unknown;
      } catch {
        return;
      }

      const event = parseAdminBookingEventsMessage(payload);
      if (!event) return;
      if (event.type === "connection.ready") {
        hasConnected = true;
        reconnectAttempt = 0;
        callbacks.onConnectionStateChange("connected");
        callbacks.onReady();
        return;
      }
      callbacks.onEvent(event);
    };

    connection.onclose = (event: CloseEvent) => {
      if (socket !== connection) return;
      socket = null;
      if (stopped) return;
      if (event.code === 4401 || event.code === 4403) {
        callbacks.onConnectionStateChange("disconnected");
        return;
      }
      reconnect();
    };

    connection.onerror = () => connection.close();
  };

  connect();

  return () => {
    stopped = true;
    if (retryTimer !== null) window.clearTimeout(retryTimer);
    socket?.close();
    socket = null;
  };
}
