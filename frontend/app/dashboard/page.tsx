"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { ArrowRight } from "lucide-react";
import { AppShell, RoleGate } from "@/components/app-shell";
import { ServiceCard } from "@/components/service-card";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  StatusBadge,
} from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, formatTime } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type { Booking } from "@/lib/types";

function isUpcoming(booking: Booking): boolean {
  const start = new Date(`${booking.booking_date}T${booking.start_time}`);
  return start > new Date() && booking.status !== "CANCELLED";
}

function CustomerDashboardContent() {
  const [reload, setReload] = useState(0);

  const loadDashboard = useCallback(async () => {
    const [bookings, services] = await Promise.all([
      api.customerBookings({
        page: 1,
        size: 10,
        sort_by: "booking_date",
        sort_order: "asc",
      }),
      api.services({ page: 1, size: 4, sort_by: "name", sort_order: "asc" }),
    ]);
    return { bookings, services };
  }, []);
  const {
    data: dashboard,
    error,
    loading,
  } = useApiResource(`dashboard-${reload}`, loadDashboard);
  const bookings = dashboard?.bookings ?? null;
  const services = dashboard?.services ?? null;

  const upcoming = bookings?.items.filter(isUpcoming) ?? [];

  return (
    <AppShell wide>
      <PageHeading
        title="Your bookings, at a glance."
        description="Manage appointments and discover available services."
        action={<Link className="button button-dark" href="/services">Find a service <ArrowRight aria-hidden="true" size={15} /></Link>}
      />
      {loading ? <LoadingState label="Loading your dashboard" /> : null}
      {!loading && error ? (
        <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
      ) : null}
      {!loading && !error ? (
        <div className="dashboard-grid">
          <section>
            <div className="section-heading">
              <h2>Upcoming bookings</h2>
              <Link className="text-link" href="/bookings">All bookings <ArrowRight aria-hidden="true" size={15} /></Link>
            </div>
            {upcoming.length === 0 ? (
              <EmptyState
                action={{ href: "/services", label: "Browse services" }}
                message="When you request an appointment, its date and status will appear here."
                title="No upcoming bookings"
              />
            ) : (
              <div className="dashboard-list">
                {upcoming.slice(0, 5).map((booking) => (
                  <div className="dashboard-list-row" key={booking.id}>
                    <div>
                      <strong>{booking.service_name} (#{booking.service_id})</strong>
                      <span>{formatDate(booking.booking_date)} · {formatTime(booking.start_time)}</span>
                    </div>
                    <StatusBadge status={booking.status} />
                  </div>
                ))}
              </div>
            )}
          </section>
          <section>
            <div className="section-heading">
              <h2>Explore services</h2>
              <Link className="text-link" href="/services">See all <ArrowRight aria-hidden="true" size={15} /></Link>
            </div>
            {!services || services.items.length === 0 ? (
              <EmptyState
                message="There are no active services to browse right now."
                title="No services available"
              />
            ) : (
              <div className="dashboard-service-list">
                {services.items.slice(0, 3).map((service) => (
                  <ServiceCard key={service.id} service={service} />
                ))}
              </div>
            )}
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}

export default function CustomerDashboardPage() {
  return (
    <RoleGate role="CUSTOMER">
      <CustomerDashboardContent />
    </RoleGate>
  );
}
