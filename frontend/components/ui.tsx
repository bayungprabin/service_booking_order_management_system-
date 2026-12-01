"use client";

import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";
import { AlertCircle, ArrowLeft, ArrowRight, LoaderCircle } from "lucide-react";
import type { BookingStatus } from "@/lib/types";

export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div aria-live="polite" className="state-panel loading-state" role="status">
      <LoaderCircle aria-hidden="true" className="spinner" size={22} />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state-panel error-state" role="alert">
      <AlertCircle aria-hidden="true" size={22} />
      <div>
        <h2>We couldn’t load this page</h2>
        <p>{message}</p>
        <div className="button-row">
          {onRetry ? (
            <button className="button button-dark" onClick={onRetry} type="button">
              Try again
            </button>
          ) : null}
          <Link className="text-link" href="/services">Browse services</Link>
        </div>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  message,
  action,
}: {
  title: string;
  message: string;
  action?: { href: string; label: string };
}) {
  return (
    <div className="state-panel empty-state">
      <span aria-hidden="true" className="empty-index">—</span>
      <div>
        <h2>{title}</h2>
        <p>{message}</p>
        {action ? (
          <Link className="text-link" href={action.href}>
            {action.label} <ArrowRight aria-hidden="true" size={15} />
          </Link>
        ) : null}
      </div>
    </div>
  );
}

export function PageHeading({
  title,
  description,
  action,
}: {
  title: ReactNode;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        {description ? <p>{description}</p> : null}
      </div>
      {action ? <div className="heading-action">{action}</div> : null}
    </div>
  );
}

export function StatusBadge({ status }: { status: BookingStatus }) {
  const label = status.replaceAll("_", " ").toLowerCase();
  return (
    <span className={`status-badge status-${status.toLowerCase()}`}>
      <span aria-hidden="true" className="status-dot" />
      {label}
    </span>
  );
}

export function Pagination({
  page,
  size,
  total,
  onPageChange,
}: {
  page: number;
  size: number;
  total: number;
  onPageChange: (page: number) => void;
}) {
  const pageCount = Math.max(1, Math.ceil(total / size));
  const start = total === 0 ? 0 : (page - 1) * size + 1;
  const end = Math.min(page * size, total);

  return (
    <nav aria-label="Pagination" className="pagination">
      <span className="pagination-count">{start}–{end} of {total}</span>
      <div className="pagination-actions">
        <button
          aria-label="Previous page"
          className="button button-outline button-small"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          type="button"
        >
          <ArrowLeft aria-hidden="true" size={15} /> Previous
        </button>
        <span aria-current="page" className="pagination-current">
          {page} / {pageCount}
        </span>
        <button
          aria-label="Next page"
          className="button button-outline button-small"
          disabled={page >= pageCount}
          onClick={() => onPageChange(page + 1)}
          type="button"
        >
          Next <ArrowRight aria-hidden="true" size={15} />
        </button>
      </div>
    </nav>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  destructive = false,
  busy = false,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  destructive?: boolean;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      aria-labelledby="confirm-title"
      aria-describedby="confirm-message"
      className="confirm-dialog"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onCancel();
      }}
      ref={dialogRef}
    >
      <h2 id="confirm-title">{title}</h2>
      <p id="confirm-message">{message}</p>
      <div className="button-row dialog-actions">
        <button
          className="button button-outline"
          disabled={busy}
          onClick={onCancel}
          type="button"
        >
          Keep it
        </button>
        <button
          className={`button ${destructive ? "button-danger" : "button-dark"}`}
          disabled={busy}
          onClick={onConfirm}
          type="button"
        >
          {busy ? "Working…" : confirmLabel}
        </button>
      </div>
    </dialog>
  );
}

export function InlineError({ children }: { children: ReactNode }) {
  return <p className="inline-error" role="alert">{children}</p>;
}
