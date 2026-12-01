---
version: 1
slug: "frontend-app-services-page-tsx"
primary_target: "frontend/app/services/page.tsx"
related_targets: []
---

## Scope

Responsive web app for public service discovery, customer booking, and administrator operations. Mode: Operate.

## Audience and task

Customers discover an active service, choose a future date and time, and manage eligible bookings. Administrators monitor booking statuses and manage services and bookings. The first-viewport proof is a usable service catalogue with real search, price filters, and booking actions.

## Constraints

Use the existing FastAPI API and its validation, pagination, role protections, and booking transitions. No logo, product-specific imagery, or confirmed service catalogue is present; do not invent brand claims or display synthetic records as live data. Keep navigation, fields, buttons, tables, dialogs, loading/error/empty states, and mobile reflow clear and accessible.

## Direction contract

THESIS: A service index makes discovery and booking status quick to scan; it refuses a generic, card-heavy dashboard that hides the catalogue behind hero metrics.

OWN-WORLD: The user-selected Swiss Service Index uses cobalt (#2445c7), lime (#d9ed63), off-white (#f3f3ed), and ink (#202320), with visible grid alignment, strong numerals, and compact neutral copy. Its signature is the same precise grid carrying service results, filter scope, and booking status. Use color for shell, selection, and meaningful states, not as a lone accent.

STORY: Customers move from search and price filters to service details, then choose a future date/time and review their bookings. Admins scan status totals, edit services, and apply only valid next booking states.

FIRST VIEWPORT: The service catalogue opens under a cobalt top navigation. A large two-line “Find a service. Book a time.” heading leads into a left filter column and a two-column results area. Real service names, durations, prices, and a details action are immediately scannable; the next booking sits in a lime summary strip when one exists. Forms, dashboards, and admin tables use the same grid and color roles without changing familiar web controls.

FORM: Swiss Service Index, chosen by the user as the second of three dealt composition sketches; composition seed: seed:6c72a19366414aab. The follow-up direction roll assigned a botanical folio (seed:2efaf45482b5796c), but that conflicts with the user's explicit selection and is not adopted.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Unresolved decisions

The backend has no service availability calendar or stats endpoint. The booking form will use the API's future date/time validation, and status totals will use the paginated admin endpoint's `total` values.
