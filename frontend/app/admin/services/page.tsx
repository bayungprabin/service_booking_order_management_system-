"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useCallback, useState, type FormEvent } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell, RoleGate } from "@/components/app-shell";
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  InlineError,
  LoadingState,
  PageHeading,
  Pagination,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { formatPrice } from "@/lib/format";
import { useApiResource } from "@/lib/use-api-resource";
import type { Service, ServiceFilters, ServicePayload } from "@/lib/types";

const PAGE_SIZE = 10;

const serviceSchema = z.object({
  name: z.string().trim().min(1, "Enter a service name.").max(255),
  description: z.string().max(5000, "Description must be 5,000 characters or fewer."),
  price: z.number().finite("Enter a valid price.").min(0, "Price cannot be negative."),
  duration_minutes: z.number().int("Enter a whole number of minutes.").positive("Duration must be greater than zero."),
});

type ServiceValues = z.infer<typeof serviceSchema>;

function ServiceEditor({
  service,
  onCancel,
  onSaved,
}: {
  service: Service | null;
  onCancel: () => void;
  onSaved: () => void;
}) {
  const [requestError, setRequestError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ServiceValues>({
    resolver: zodResolver(serviceSchema),
    defaultValues: {
      name: service?.name ?? "",
      description: service?.description ?? "",
      price: service ? Number(service.price) : 0,
      duration_minutes: service?.duration_minutes ?? 30,
    },
  });

  const onSubmit = async (values: ServiceValues) => {
    setRequestError(null);
    const payload: ServicePayload = {
      name: values.name.trim(),
      description: values.description.trim() || null,
      price: values.price,
      duration_minutes: values.duration_minutes,
    };
    try {
      if (service) {
        await api.updateService(service.id, payload);
      } else {
        await api.createService(payload);
      }
      onSaved();
    } catch (cause) {
      setRequestError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t save this service. Check your connection and try again.",
      );
    }
  };

  return (
    <section className="surface service-form-panel">
      {/* <div className="section-heading">
        <h2>{service ? `Edit ${service.name}` : "Create a service"}</h2>
        {service ? <button className="text-link" onClick={onCancel} type="button">Close editor</button> : null}
      </div> */}
      {requestError ? <InlineError>{requestError}</InlineError> : null}
      <form className="form-stack" onSubmit={handleSubmit(onSubmit)} noValidate>
        <div className="form-grid">
          <div className="field-group">
            <label className="field-label" htmlFor="service-name">Service name</label>
            <input id="service-name" className="input" aria-invalid={Boolean(errors.name)} {...register("name")} />
            {errors.name ? <InlineError>{errors.name.message}</InlineError> : null}
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="service-price">Price</label>
            <input id="service-price" className="input" min="0" step="0.01" type="number" aria-invalid={Boolean(errors.price)} {...register("price", { valueAsNumber: true })} />
            {errors.price ? <InlineError>{errors.price.message}</InlineError> : null}
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="service-duration">Duration in minutes</label>
            <input id="service-duration" className="input" min="1" step="1" type="number" aria-invalid={Boolean(errors.duration_minutes)} {...register("duration_minutes", { valueAsNumber: true })} />
            {errors.duration_minutes ? <InlineError>{errors.duration_minutes.message}</InlineError> : null}
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="service-description">Description <span className="muted">(optional)</span></label>
            <textarea id="service-description" className="textarea" maxLength={5000} aria-invalid={Boolean(errors.description)} {...register("description")} />
            {errors.description ? <InlineError>{errors.description.message}</InlineError> : null}
          </div>
        </div>
        <div className="button-row">
          <button className="button button-dark" disabled={isSubmitting} type="submit">
            {isSubmitting ? "Saving…" : service ? "Save changes" : "Create service"}
          </button>
          {service ? <button className="button button-outline" onClick={onCancel} type="button">Cancel</button> : null}
        </div>
      </form>
    </section>
  );
}

function AdminServicesContent() {
  const [searchText, setSearchText] = useState("");
  const [filters, setFilters] = useState<ServiceFilters>({ sort_by: "name", sort_order: "asc", page: 1 });
  const [editing, setEditing] = useState<Service | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [deactivating, setDeactivating] = useState<Service | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);

  const loadServices = useCallback(
    () => api.services({ ...filters, page: filters.page ?? 1, size: PAGE_SIZE }),
    [filters],
  );
  const {
    data: result,
    error,
    loading,
  } = useApiResource(`admin-services-${JSON.stringify([filters, reload])}`, loadServices);

  const applySearch = useCallback((event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFilters((current) => ({ ...current, search: searchText.trim() || undefined, page: 1 }));
  }, [searchText]);

  const saved = () => {
    setEditing(null);
    setCreateOpen(false);
    setActionSuccess("Service saved.");
    setReload((count) => count + 1);
  };

  const deactivate = async () => {
    if (!deactivating) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.deactivateService(deactivating.id);
      setActionSuccess(`${deactivating.name} is no longer listed.`);
      setDeactivating(null);
      setReload((count) => count + 1);
    } catch (cause) {
      setActionError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t deactivate this service. Check your connection and try again.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell wide>
      <PageHeading
        title="Manage services."
        description="Create and update the services customers can browse and book."
        action={
          <button
            className="button button-dark"
            onClick={() => {
              setCreateOpen((open) => !open);
              setEditing(null);
              setActionError(null);
            }}
            type="button"
          >
            {createOpen ? "Close form" : "Create service"}
          </button>
        }
      />
      {createOpen ? <ServiceEditor onCancel={() => setCreateOpen(false)} onSaved={saved} service={null} /> : null}
      {actionError ? <div className="notice notice-error" role="alert">{actionError}</div> : null}
      {actionSuccess ? <div className="notice" role="status">{actionSuccess}</div> : null}
      <form className="status-filter-row" onSubmit={applySearch}>
        <div className="field-group">
          <label className="field-label" htmlFor="service-admin-search">Search active services</label>
          <input
            className="input"
            id="service-admin-search"
            onChange={(event) => setSearchText(event.target.value)}
            placeholder="Service name"
            value={searchText}
          />
        </div>
        <button className="button button-dark" type="submit">Search</button>
      </form>
      {editing ? <ServiceEditor key={editing.id} onCancel={() => setEditing(null)} onSaved={saved} service={editing} /> : null}
      {loading ? <LoadingState label="Loading services" /> : null}
      {!loading && error ? <ErrorState message={error} onRetry={() => setReload((count) => count + 1)} /> : null}
      {!loading && !error && result?.items.length === 0 ? (
        <EmptyState
          message={filters.search ? "Try a different search or create a new service." : "Create the first service customers can book."}
          title={filters.search ? "No services match" : "No active services"}
        />
      ) : null}
      {!loading && !error && result && result.items.length > 0 ? (
        <>
          <div aria-label="Active services" className="management-list">
            {result.items.map((service) => (
              <article className="management-row" key={service.id}>
                <div><strong>{service.name}</strong><span className="small-copy">Service #{service.id}</span></div>
                <div className="small-copy">{service.description || "No description"}</div>
                <div className="small-copy">{formatPrice(service.price)}</div>
                <div className="small-copy">{service.duration_minutes} min</div>
                <div className="button-row">
                  <button
                    className="button button-outline button-small"
                    onClick={() => {
                      setCreateOpen(false);
                      setActionError(null);
                      setEditing(service);
                    }}
                    type="button"
                  >
                    Edit
                  </button>
                  <button
                    className="button button-outline button-small"
                    onClick={() => {
                      setActionError(null);
                      setDeactivating(service);
                    }}
                    type="button"
                  >
                    Deactivate
                  </button>
                </div>
              </article>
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
      <ConfirmDialog
        busy={busy}
        confirmLabel="Deactivate service"
        destructive
        message={deactivating ? `${deactivating.name} will no longer appear in public service listings.` : ""}
        onCancel={() => setDeactivating(null)}
        onConfirm={deactivate}
        open={deactivating !== null}
        title="Deactivate this service?"
      />
    </AppShell>
  );
}

export default function AdminServicesPage() {
  return (
    <RoleGate role="ADMIN">
      <AdminServicesContent />
    </RoleGate>
  );
}
