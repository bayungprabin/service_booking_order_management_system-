"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";
import { ArrowLeft, ArrowRight, Clock3 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { EmptyState, ErrorState, LoadingState, PageHeading } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatPrice } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type { Service } from "@/lib/types";

export default function ServiceDetailsPage() {
  const params = useParams<{ id: string }>();
  const serviceId = Number(params.id);
  const [reload, setReload] = useState(0);
  const { user } = useAuth();

  const loadService = useCallback(async () => {
    if (!Number.isInteger(serviceId) || serviceId < 1) {
      throw new Error("That service address is not valid.");
    }
    return api.service(serviceId);
  }, [serviceId]);
  const { data: service, error, loading } = useApiResource<Service>(
    `${serviceId}:${reload}`,
    loadService,
  );

  return (
    <AppShell>
      <Link className="text-link back-link" href="/services">
        <ArrowLeft aria-hidden="true" size={15} /> All services
      </Link>
      {loading ? <LoadingState label="Loading service details" /> : null}
      {!loading && error ? (
        <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
      ) : null}
      {!loading && !error && !service ? (
        <EmptyState message="This service may have been removed or is no longer available." title="Service not found" />
      ) : null}
      {!loading && !error && service ? (
        <>
          <PageHeading title={service.name} />
          <div className="detail-grid">
            <section className="surface detail-description">
              <span className="section-label">Service details</span>
              <h2>What to expect</h2>
              <p>{service.description || "No additional description has been provided for this service."}</p>
              <div className="detail-meta">
                <div>
                  <span className="section-label">Duration</span>
                  <strong><Clock3 aria-hidden="true" size={15} /> {service.duration_minutes} minutes</strong>
                </div>
                <div>
                  <span className="section-label">Price</span>
                  <strong>{formatPrice(service.price)}</strong>
                </div>
              </div>
            </section>
            <aside className="surface booking-form-panel">
              <span className="section-label">Ready when you are</span>
              <h2>Choose a time</h2>
              <p className="small-copy">
                Pick a date and start time for this service. The booking is confirmed when the provider reviews it.
              </p>
              {user?.role === "ADMIN" ? (
                <Link className="button button-dark" href="/admin/services">
                  Manage services <ArrowRight aria-hidden="true" size={15} />
                </Link>
              ) : (
                <Link
                  className="button button-dark"
                  href={
                    user
                      ? `/services/${service.id}/book`
                      : `/login?returnTo=${encodeURIComponent(`/services/${service.id}/book`)}`
                  }
                >
                  {user ? "Book this service" : "Sign in to book"}
                  <ArrowRight aria-hidden="true" size={15} />
                </Link>
              )}
            </aside>
          </div>
        </>
      ) : null}
    </AppShell>
  );
}
