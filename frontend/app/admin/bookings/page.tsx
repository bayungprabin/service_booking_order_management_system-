"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AppShell, RoleGate } from "@/components/app-shell";
import {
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
  subscribeToAdminBookingEvents,
  type AdminBookingConnectionState,
} from "@/lib/admin-booking-events";
import {
  bookingStatuses,
  formatDate,
  formatTime,
  validNextStatuses,
} from "@/lib/format";
import type { AdminBooking, BookingFilters, BookingStatus } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

const PAGE_SIZE = 10;
const CONNECTION_STATE_LABELS: Record<AdminBookingConnectionState, string> = {
  connecting: "Connecting to live updates…",
  connected: "Live updates connected.",
  reconnecting: "Reconnecting live updates…",
  disconnected: "Live updates disconnected.",
};

function AdminBookingsContent() {
  const [statusInput, setStatusInput] = useState<BookingStatus | "">("");
  const [dateFromInput, setDateFromInput] = useState("");
  const [dateToInput, setDateToInput] = useState("");
  const [filters, setFilters] = useState<BookingFilters>({
    sort_by: "booking_date",
    sort_order: "desc",
    page: 1,
  });
  const [filterError, setFilterError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [reload, setReload] = useState(0);
  const [connectionState, setConnectionState] =
    useState<AdminBookingConnectionState>("connecting");

  const refreshBookings = useCallback(() => {
    setReload((count) => count + 1);
  }, []);
  const loadBookings = useCallback(
    () => api.adminBookings({ ...filters, page: filters.page ?? 1, size: PAGE_SIZE }),
    [filters],
  );
  const {
    data: result,
    error,
    loading,
  } = useApiResource(`admin-bookings-${JSON.stringify([filters, reload])}`, loadBookings);

  useEffect(
    () =>
      subscribeToAdminBookingEvents({
        onEvent: refreshBookings,
        onReady: refreshBookings,
        onConnectionStateChange: setConnectionState,
      }),
    [refreshBookings],
  );

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (dateFromInput && dateToInput && dateFromInput > dateToInput) {
      setFilterError("The start date must be on or before the end date.");
      return;
    }
    setFilterError(null);
    setFilters({
      status: statusInput || undefined,
      date_from: dateFromInput || undefined,
      date_to: dateToInput || undefined,
      sort_by: "booking_date",
      sort_order: "desc",
      page: 1,
    });
  };

  const clearFilters = () => {
    setStatusInput("");
    setDateFromInput("");
    setDateToInput("");
    setFilterError(null);
    setFilters({ sort_by: "booking_date", sort_order: "desc", page: 1 });
  };

  const updateStatus = async (booking: AdminBooking, rawStatus: string) => {
    if (!rawStatus) return;
    const nextStatus = bookingStatuses.find((status) => status === rawStatus);
    if (!nextStatus) {
      setActionError("Select a valid next status.");
      return;
    }
    if (!validNextStatuses[booking.status].includes(nextStatus)) {
      setActionError("That status change is not available. Refresh the list and try again.");
      return;
    }
    setUpdatingId(booking.id);
    setActionError(null);
    setActionSuccess(null);
    try {
      await api.updateBookingStatus(booking.id, nextStatus);
      setActionSuccess(`Booking #${booking.id} is now ${nextStatus.replaceAll("_", " ").toLowerCase()}.`);
      setReload((count) => count + 1);
    } catch (cause) {
      setActionError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t update this booking. Check your connection and try again.",
      );
      if (cause instanceof ApiError && cause.status === 409) {
        refreshBookings();
      }
    } finally {
      setUpdatingId(null);
    }
  };

  return (
    <AppShell wide>
      <PageHeading
        title="Manage bookings."
        description="Filter by status or date, then move each booking to a valid next state."
      />
      <p aria-live="polite" className="small-copy" role="status">
        {CONNECTION_STATE_LABELS[connectionState]}
      </p>
      <form className="status-filter-row" onSubmit={applyFilters}>
        <div className="field-group">
          <label className="field-label" htmlFor="admin-status">Status</label>
          <select
            className="select"
            id="admin-status"
            onChange={(event) => setStatusInput(event.target.value as BookingStatus | "")}
            value={statusInput}
          >
            <option value="">All </option>
            {bookingStatuses.map((status) => (
              <option key={status} value={status}>{status.replaceAll("_", " ")}</option>
            ))}
          </select>
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="date-from">From</label>
          <input
            className="input"
            id="date-from"
            onChange={(event) => setDateFromInput(event.target.value)}
            type="date"
            value={dateFromInput}
          />
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="date-to">Through</label>
          <input
            className="input"
            id="date-to"
            onChange={(event) => setDateToInput(event.target.value)}
            type="date"
            value={dateToInput}
          />
        </div>
        <button className="button button-dark" type="submit">Apply filters</button>
        <button className="button button-outline" onClick={clearFilters} type="button">Clear</button>
      </form>
      {filterError ? <InlineError>{filterError}</InlineError> : null}
      {actionError ? <div className="notice notice-error" role="alert"><InlineError>{actionError}</InlineError></div> : null}
      {actionSuccess ? <div className="notice" role="status">{actionSuccess}</div> : null}
      {loading ? <LoadingState label="Loading bookings" /> : null}
      {!loading && error ? (
        <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
      ) : null}
      {!loading && !error && result?.items.length === 0 ? (
        <EmptyState
          message="Change the filters or check back when customers have requested appointments."
          title="No bookings match these filters"
        />
      ) : null}
      {!loading && !error && result && result.items.length > 0 ? (
        <>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Booking</th>
                  <th scope="col">Customer</th>
                  <th scope="col">Service</th>
                  <th scope="col">Date and time</th>
                  <th scope="col">Status</th>
                  <th scope="col">Next action</th>
                </tr>
              </thead>
              <tbody>
                {result.items.map((booking) => {
                  const nextStatuses = validNextStatuses[booking.status];
                  return (
                    <tr key={booking.id}>
                      <td>#{booking.id}</td>
                      <td>{booking.customer_full_name}</td>
                      <td>{booking.service_name} (#{booking.service_id})</td>
                      <td>{formatDate(booking.booking_date)}<br />{formatTime(booking.start_time)}</td>
                      <td><StatusBadge status={booking.status} /></td>
                      <td>
                        {nextStatuses.length > 0 ? (
                          <label className="sr-only" htmlFor={`status-${booking.id}`}>
                            Change status for booking {booking.id}
                          </label>
                        ) : (
                          <span className="small-copy">No further actions</span>
                        )}
                        {nextStatuses.length > 0 ? (
                          <select
                            className="select status-select"
                            disabled={updatingId === booking.id}
                            id={`status-${booking.id}`}
                            onChange={(event) => void updateStatus(booking, event.target.value)}
                            value=""
                          >
                            <option value="">Choose next status</option>
                            {nextStatuses.map((nextStatus) => (
                              <option key={nextStatus} value={nextStatus}>
                                {nextStatus.replaceAll("_", " ")}
                              </option>
                            ))}
                          </select>
                        ) : null}
                        {updatingId === booking.id ? <span className="field-hint">Updating…</span> : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination
            onPageChange={(page) => setFilters((current) => ({ ...current, page }))}
            page={result.page}
            size={result.size}
            total={result.total}
          />
        </>
      ) : null}
    </AppShell>
  );
}

export default function AdminBookingsPage() {
  return (
    <RoleGate role="ADMIN">
      <AdminBookingsContent />
    </RoleGate>
  );
}
