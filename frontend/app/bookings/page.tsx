"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { AppShell, RoleGate } from "@/components/app-shell";
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  InlineError,
  LoadingState,
  PageHeading,
  Pagination,
  StatusBadge,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import {
  subscribeToBookingEvents,
  type BookingEventsConnectionState,
} from "@/lib/booking-events";
import { bookingStatuses, formatDate, formatTime } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type {
  Booking,
  BookingStatus,
  BookingStatusChangedEvent,
} from "@/lib/types";

const PAGE_SIZE = 10;
const CONNECTION_STATE_LABELS: Record<BookingEventsConnectionState, string> = {
  connecting: "Connecting to live updates…",
  connected: "Live updates connected.",
  reconnecting: "Reconnecting live updates…",
  disconnected: "Live updates disconnected.",
};

function CustomerBookingsContent() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<BookingStatus | "">("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [selected, setSelected] = useState<Booking | null>(null);
  const [canceling, setCanceling] = useState(false);
  const [reload, setReload] = useState(0);
  const [connectionState, setConnectionState] =
    useState<BookingEventsConnectionState>("connecting");

  const refreshBookings = useCallback((event?: BookingStatusChangedEvent) => {
    setReload((count) => count + 1);
    if (
      event &&
      event.status !== "PENDING" &&
      event.status !== "CONFIRMED"
    ) {
      setSelected((current) =>
        current?.id === event.booking_id ? null : current,
      );
    }
  }, []);
  const loadBookings = useCallback(
    () =>
      api.customerBookings({
        page,
        size: PAGE_SIZE,
        status: status || undefined,
        sort_by: "booking_date",
        sort_order: "desc",
      }),
    [page, status],
  );
  const {
    data: result,
    error,
    loading,
  } = useApiResource(`customer-bookings-${page}-${status}-${reload}`, loadBookings);

  useEffect(
    () =>
      subscribeToBookingEvents("customer", {
        onEvent: refreshBookings,
        onReady: () => refreshBookings(),
        onConnectionStateChange: setConnectionState,
      }),
    [refreshBookings],
  );

  const cancelBooking = async () => {
    if (!selected) return;
    setCanceling(true);
    setActionError(null);
    try {
      const updated = await api.cancelBooking(selected.id);
      setActionError(null);
      setActionSuccess(`Booking #${updated.id} has been cancelled.`);
      setReload((count) => count + 1);
      setSelected(null);
    } catch (cause) {
      setActionError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t cancel this booking. Check your connection and try again.",
      );
      if (cause instanceof ApiError && cause.status === 409) {
        setSelected(null);
        refreshBookings();
      }
    } finally {
      setCanceling(false);
    }
  };

  return (
    <AppShell>
      <PageHeading
        title="My bookings"
        description="Review appointment dates, notes, and current status."
        action={<Link className="button button-dark" href="/services">Find a service <ArrowRight aria-hidden="true" size={15} /></Link>}
      />
      <p aria-live="polite" className="small-copy" role="status">
        {CONNECTION_STATE_LABELS[connectionState]}
      </p>
      <div className="status-filter-row">
        <div className="field-group">
          <label className="field-label" htmlFor="booking-status">Filter by status</label>
          <select
            className="select"
            id="booking-status"
            onChange={(event) => {
              setPage(1);
              setStatus(event.target.value as BookingStatus | "");
            }}
            value={status}
          >
            <option value="">All</option>
            {bookingStatuses.map((bookingStatus) => (
              <option key={bookingStatus} value={bookingStatus}>
                {bookingStatus.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </div>
      </div>
      {actionError ? <div className="notice notice-error" role="alert"><InlineError>{actionError}</InlineError></div> : null}
      {actionSuccess ? <div className="notice" role="status">{actionSuccess}</div> : null}
      {loading ? <LoadingState label="Loading your bookings" /> : null}
      {!loading && error ? (
        <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
      ) : null}
      {!loading && !error && result?.items.length === 0 ? (
        <EmptyState
          action={{ href: "/services", label: "Browse services" }}
          message={status ? "Choose another status or browse services to make a booking." : "Your requested appointments will appear here."}
          title={status ? "No bookings with this status" : "You don’t have any bookings yet"}
        />
      ) : null}
      {!loading && !error && result && result.items.length > 0 ? (
        <>
          <div className="booking-list">
            {result.items.map((booking) => (
              <article className="booking-row" key={booking.id}>
                <div className="booking-date">
                  {formatDate(booking.booking_date)}<br />
                  <span className="muted">{formatTime(booking.start_time)}</span>
                </div>
                <div className="booking-main">
                  <strong>Booking #{booking.id}</strong>
                  <span>Service {booking.service_name} · #{booking.service_id}</span>
                </div>
                <div className="booking-service">
                  <strong>Notes</strong>
                  <span>{booking.notes || "No notes added"}</span>
                </div>
                <StatusBadge status={booking.status} />
                {booking.status === "PENDING" || booking.status === "CONFIRMED" ? (
                  <button
                    className="button button-outline button-small"
                    onClick={() => {
                      setActionError(null);
                      setActionSuccess(null);
                      setSelected(booking);
                    }}
                    type="button"
                  >
                    Cancel
                  </button>
                ) : null}
              </article>
            ))}
          </div>
          <Pagination
            onPageChange={setPage}
            page={result.page}
            size={result.size}
            total={result.total}
          />
        </>
      ) : null}
      <ConfirmDialog
        busy={canceling}
        confirmLabel="Cancel booking"
        destructive
        message="This action can’t be undone. Cancellation rules still apply to this booking."
        onCancel={() => setSelected(null)}
        onConfirm={cancelBooking}
        open={selected !== null}
        title="Cancel this booking?"
      />
    </AppShell>
  );
}

export default function CustomerBookingsPage() {
  return (
    <RoleGate role="CUSTOMER">
      <CustomerBookingsContent />
    </RoleGate>
  );
}
