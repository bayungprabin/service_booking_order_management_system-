"use client";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import { RotateCcw, Search } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ServiceCard } from "@/components/service-card";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Pagination,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatTime } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type { Booking, Page, Service, ServiceFilters } from "@/lib/types";

const PAGE_SIZE = 8;

export default function ServicesPage() {
  const [search, setSearch] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sortBy, setSortBy] = useState<ServiceFilters["sort_by"]>("name");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
  const [filters, setFilters] = useState<ServiceFilters>({ sort_by: "name" });
  const [filterError, setFilterError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const { user } = useAuth();

  const requestKey = JSON.stringify([filters, reload]);
  const loadServices = useCallback(
    () => api.services({ ...filters, page: filters.page ?? 1, size: PAGE_SIZE }),
    [filters],
  );
  const { data: result, error, loading } = useApiResource<Page<Service>>(
    requestKey,
    loadServices,
  );
  const loadUpcomingBooking = useCallback(async (): Promise<Booking | null> => {
    if (user?.role !== "CUSTOMER") return null;
    const page = await api.customerBookings({
      page: 1,
      size: 100,
      sort_by: "booking_date",
      sort_order: "asc",
    });
    const now = new Date();
    return (
      page.items.find((booking) => {
        const start = new Date(`${booking.booking_date}T${booking.start_time}`);
        return start > now && booking.status !== "CANCELLED";
      }) ?? null
    );
  }, [user]);
  const {
    data: upcomingBooking,
    error: bookingError,
  } = useApiResource(`next-booking-${user?.id ?? "guest"}`, loadUpcomingBooking);

  const applyFilters = useCallback(
    (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const lower = minPrice.trim() ? Number(minPrice) : undefined;
      const upper = maxPrice.trim() ? Number(maxPrice) : undefined;
      if (
        (lower !== undefined && (!Number.isFinite(lower) || lower < 0)) ||
        (upper !== undefined && (!Number.isFinite(upper) || upper < 0))
      ) {
        setFilterError("Enter a valid non-negative price.");
        return;
      }
      if (lower !== undefined && upper !== undefined && lower > upper) {
        setFilterError("Minimum price cannot be greater than maximum price.");
        return;
      }
      setFilterError(null);
      setFilters({
        search: search.trim() || undefined,
        min_price: lower === undefined ? undefined : String(lower),
        max_price: upper === undefined ? undefined : String(upper),
        sort_by: sortBy,
        sort_order: sortOrder,
        page: 1,
      });
    },
    [maxPrice, minPrice, search, sortBy, sortOrder],
  );

  const resetFilters = () => {
    setSearch("");
    setMinPrice("");
    setMaxPrice("");
    setSortBy("name");
    setSortOrder("asc");
    setFilterError(null);
    setFilters({ sort_by: "name", page: 1 });
  };

  return (
    <AppShell wide>
      <PageHeading
        title={<><span className="title-line">Find a service.</span><span className="title-line">Book a time.</span></>}
        description="Browse available services, compare details, and choose an appointment that fits your schedule."
      />
      {filterError ? <p className="inline-error filter-error" role="alert">{filterError}</p> : null}
      <div className="service-layout">
        <form className="filter-panel" onSubmit={applyFilters}>
          <h2>Filter services</h2>
          <div className="field-group">
            <label className="field-label" htmlFor="service-search">Search</label>
            <input
              className="input"
              id="service-search"
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Service name"
              value={search}
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="min-price">Minimum price</label>
            <input
              className="input"
              id="min-price"
              min="0"
              onChange={(event) => setMinPrice(event.target.value)}
              placeholder="No minimum"
              step="0.01"
              type="number"
              value={minPrice}
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="max-price">Maximum price</label>
            <input
              className="input"
              id="max-price"
              min="0"
              onChange={(event) => setMaxPrice(event.target.value)}
              placeholder="No maximum"
              step="0.01"
              type="number"
              value={maxPrice}
            />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="sort-by">Sort by</label>
            <select
              className="select"
              id="sort-by"
              onChange={(event) => setSortBy(event.target.value as ServiceFilters["sort_by"])}
              value={sortBy}
            >
              <option value="name">Name</option>
              <option value="price">Price</option>
              <option value="duration_minutes">Duration</option>
            </select>
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="sort-order">Order</label>
            <select
              className="select"
              id="sort-order"
              onChange={(event) => setSortOrder(event.target.value as "asc" | "desc")}
              value={sortOrder}
            >
              <option value="asc">Ascending</option>
              <option value="desc">Descending</option>
            </select>
          </div>
          <div className="filter-actions">
            <button className="button button-dark" type="submit">
              <Search aria-hidden="true" size={16} /> Apply filters
            </button>
            <button
              aria-label="Clear filters"
              className="button button-outline icon-only"
              onClick={resetFilters}
              title="Clear filters"
              type="button"
            >
              <RotateCcw aria-hidden="true" size={16} />
            </button>
          </div>
        </form>

        <section aria-labelledby="results-title">
          <div className="results-toolbar">
            <h2 id="results-title">Available services</h2>
            {result ? (
              <span className="small-copy">
                {result.total} {result.total === 1 ? "service" : "services"}
              </span>
            ) : null}
          </div>
          {loading ? <LoadingState label="Loading services" /> : null}
          {!loading && error ? (
            <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} />
          ) : null}
          {!loading && !error && result?.items.length === 0 ? (
            <EmptyState
              message="Try a different search or remove a price filter."
              title="No services match those filters"
            />
          ) : null}
          {!loading && !error && result && result.items.length > 0 ? (
            <>
              <div className="service-grid">
                {result.items.map((service) => (
                  <ServiceCard key={service.id} service={service} />
                ))}
              </div>
              <Pagination
                onPageChange={(page) => setFilters((current) => ({ ...current, page }))}
                page={result.page}
                size={result.size}
                total={result.total}
              />
            </>
          ) : null}
          {upcomingBooking ? (
            <Link className="booking-summary booking-summary-link" href="/bookings">
              <span className="big-number">{upcomingBooking.booking_date.slice(8, 10)}</span>
              <span>
                <strong>Your next booking</strong><br />
                {upcomingBooking.service_name} (#{upcomingBooking.service_id}) · {formatDate(upcomingBooking.booking_date)} at {formatTime(upcomingBooking.start_time)}
              </span>
            </Link>
          ) : null}
          {bookingError && user?.role === "CUSTOMER" ? (
            <div className="notice notice-error booking-summary-error" role="alert">
              Your next booking couldn’t be loaded: {bookingError}
            </div>
          ) : null}
        </section>
      </div>
    </AppShell>
  );
}
