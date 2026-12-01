"use client";

import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell, RoleGate } from "@/components/app-shell";
import { InlineError, LoadingState, PageHeading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatPrice } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type { Service } from "@/lib/types";

const bookingSchema = z
  .object({
    booking_date: z.string().min(1, "Choose a booking date."),
    start_time: z.string().min(1, "Choose a start time."),
    notes: z.string().max(5000, "Notes must be 5,000 characters or fewer."),
  })
  .superRefine((values, context) => {
    if (!values.booking_date || !values.start_time) return;
    const start = new Date(`${values.booking_date}T${values.start_time}`);
    if (Number.isNaN(start.getTime()) || start <= new Date()) {
      context.addIssue({
        code: "custom",
        message: "Choose a future date and time.",
        path: ["booking_date"],
      });
    }
  });

type BookingValues = z.infer<typeof bookingSchema>;

function localDateValue(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function BookingFormPageContent() {
  const params = useParams<{ id: string }>();
  const serviceId = Number(params.id);
  const router = useRouter();
  const [requestError, setRequestError] = useState<string | null>(null);
  const [created, setCreated] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<BookingValues>({
    resolver: zodResolver(bookingSchema),
    defaultValues: { booking_date: "", start_time: "", notes: "" },
  });

  const loadService = useCallback(async () => {
    if (!Number.isInteger(serviceId) || serviceId < 1) {
      throw new Error("That service address is not valid.");
    }
    return api.service(serviceId);
  }, [serviceId]);
  const {
    data: service,
    error: serviceError,
    loading,
  } = useApiResource<Service>(String(serviceId), loadService);

  const onSubmit = async (values: BookingValues) => {
    setRequestError(null);
    setCreated(false);
    try {
      await api.createBooking({
        service_id: serviceId,
        booking_date: values.booking_date,
        start_time: values.start_time,
        notes: values.notes.trim() || null,
      });
      setCreated(true);
    } catch (cause) {
      setRequestError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t create the booking. Check your connection and try again.",
      );
    }
  };

  return (
    <AppShell>
      <PageHeading
        title="Choose a time."
        description="Select a future date and start time. Your booking will begin as pending."
      />
      {loading ? <LoadingState label="Loading service details" /> : null}
      {!loading && serviceError ? (
        <div className="state-panel error-state" role="alert">
          <div>
            <h2>This service isn’t available</h2>
            <p>{serviceError}</p>
            <Link className="text-link" href="/services">Browse services</Link>
          </div>
        </div>
      ) : null}
      {!loading && !serviceError && service ? (
        <div className="detail-grid">
          <section className="surface detail-description">
            <span className="section-label">Booking service {service.id}</span>
            <h2>{service.name}</h2>
            <p>{service.description || "No additional description has been provided for this service."}</p>
            <div className="detail-meta">
              <div><span className="section-label">Duration</span><strong>{service.duration_minutes} minutes</strong></div>
              <div><span className="section-label">Price</span><strong>{formatPrice(service.price)}</strong></div>
            </div>
            <div className="form-actions">
              <Link className="text-link" href={`/services/${service.id}`}>Back to service details</Link>
            </div>
          </section>
          <section className="surface booking-form-panel">
            <h2>Appointment details</h2>
            {created ? (
              <div className="notice" role="status">
                <div>
                  <strong>Booking request sent.</strong>
                  <p className="small-cop">Your booking is pending confirmation.</p>
                  <div className="button-row">
                    <Link className="button button-dark" href="/bookings">View my bookings</Link>
                    <button className="button button-outline" onClick={() => router.push("/services")} type="button">Browse more</button>
                  </div>
                </div>
              </div>
            ) : (
              <>
                {requestError ? <InlineError>{requestError}</InlineError> : null}
                <form className="form-stack" onSubmit={handleSubmit(onSubmit)} noValidate>
                  <div className="field-group">
                    <label className="field-label" htmlFor="booking-date">Date</label>
                    <input
                      className="input"
                      id="booking-date"
                      min={localDateValue(new Date())}
                      type="date"
                      aria-invalid={Boolean(errors.booking_date)}
                      {...register("booking_date")}
                    />
                    {errors.booking_date ? <InlineError>{errors.booking_date.message}</InlineError> : null}
                  </div>
                  <div className="field-group">
                    <label className="field-label" htmlFor="start-time">Start time</label>
                    <input
                      className="input"
                      id="start-time"
                      type="time"
                      aria-invalid={Boolean(errors.start_time)}
                      {...register("start_time")}
                    />
                    {errors.start_time ? <InlineError>{errors.start_time.message}</InlineError> : null}
                  </div>
                  <div className="field-group">
                    <label className="field-label" htmlFor="booking-notes">Notes <span className="muted">(optional)</span></label>
                    <textarea
                      className="textarea"
                      id="booking-notes"
                      maxLength={5000}
                      placeholder="Anything the service provider should know?"
                      {...register("notes")}
                    />
                    {errors.notes ? <InlineError>{errors.notes.message}</InlineError> : null}
                  </div>
                  <button className="button button-dark" disabled={isSubmitting} type="submit">
                    {isSubmitting ? "Sending request…" : "Request booking"}
                  </button>
                </form>
              </>
            )}
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}

export default function BookingFormPage() {
  return (
    <RoleGate role="CUSTOMER">
      <BookingFormPageContent />
    </RoleGate>
  );
}
