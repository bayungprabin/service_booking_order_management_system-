"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { ArrowRight } from "lucide-react";
import { AppShell, RoleGate } from "@/components/app-shell";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  StatusBadge,
} from "@/components/ui";
import { api } from "@/lib/api";
import { bookingStatuses, formatDate, formatTime } from "@/lib/format";
import type { BookingStatus } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

type StatusCounts = Record<BookingStatus, number>;

const emptyCounts: StatusCounts = {
  PENDING: 0,
  CONFIRMED: 0,
  IN_PROGRESS: 0,
  COMPLETED: 0,
  CANCELLED: 0,
};

function AdminDashboardContent() {
  const [reload, setReload] = useState(0);

  const loadDashboard = useCallback(async () => {
    const [statusTotals, recent] = await Promise.all([
      Promise.all(
        bookingStatuses.map(async (status) => {
          const page = await api.adminBookings({ status, page: 1, size: 1 });
          return [status, page.total] as const;
        }),
      ),
      api.adminBookings({
        page: 1,
        size: 6,
        sort_by: "booking_date",
        sort_order: "desc",
      }),
    ]);
    const counts = statusTotals.reduce<StatusCounts>(
      (current, [status, total]) => ({ ...current, [status]: total }),
      { ...emptyCounts },
    );
    return { counts, recentBookings: recent.items };
  }, []);
  const {
    data: dashboard,
    error,
    loading,
  } = useApiResource(`admin-dashboard-${reload}`, loadDashboard);

  return (
    <AppShell wide>
      <PageHeading
        title="Booking overview."
        description="A clear view of every booking status and the latest schedule."
        action={<Link className="button button-dark" href="/admin/bookings">Manage bookings <ArrowRight aria-hidden="true" size={15} /></Link>}
      />
      {loading ? <LoadingState label="Loading booking totals" /> : null}
      {!loading && error ? (
        <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
      ) : null}
      {!loading && !error && dashboard ? (
        <>
          <section aria-label="Booking totals by status" className="admin-count-grid">
            {bookingStatuses.map((status) => (
              <Link
                className={`count-cell count-${status.toLowerCase()}`}
                href="/admin/bookings"
                key={status}
              >
                <span className="section-label">{status.replaceAll("_", " ")}</span>
                <div className="big-number">{dashboard.counts[status]}</div>
                <span className="small-copy">Bookings <ArrowRight aria-hidden="true" size={13} /></span>
              </Link>
            ))}
          </section>
          <div className="dashboard-grid section-block">
            <section>
              <div className="section-heading">
                <h2>Recent bookings</h2>
                <Link className="text-link" href="/admin/bookings">All bookings <ArrowRight aria-hidden="true" size={15} /></Link>
              </div>
              {dashboard.recentBookings.length === 0 ? (
                <EmptyState
                  message="New customer bookings will appear here."
                  title="No bookings yet"
                />
              ) : (
                <div className="dashboard-list">
                  {dashboard.recentBookings.map((booking) => (
                    <div className="dashboard-list-row" key={booking.id}>
                      <div>
                        <strong>Booking #{booking.id}</strong>
                        <span>{booking.customer_full_name} · {booking.service_name} (#{booking.service_id}) · {formatDate(booking.booking_date)} at {formatTime(booking.start_time)}</span>
                      </div>
                      <StatusBadge status={booking.status} />
                    </div>
                  ))}
                </div>
              )}
            </section>
            <section>
              <div className="section-heading"><h2>Manage services</h2></div>
              <div className="surface surface-pad">
                <p className="small-copy">Create a service, update its details, or remove it from public listings.</p>
                <Link className="button button-dark" href="/admin/services">
                  Open service management <ArrowRight aria-hidden="true" size={15} />
                </Link>
              </div>
            </section>
          </div>
        </>
      ) : null}
    </AppShell>
  );
}

export default function AdminDashboardPage() {
  return (
    <RoleGate role="ADMIN">
      <AdminDashboardContent />
    </RoleGate>
  );
}
