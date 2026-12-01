# Service booking and order management system

## Backend setup

Copy `.env.example` to `.env`, then start PostgreSQL and the API:

```sh
cp .env.example .env
openssl rand -hex 32
# Set JWT_SECRET_KEY in .env to the generated value.
docker compose up --build
```

The API listens at `http://localhost:8000`. Check `http://localhost:8000/health` for its health response. Compose waits for PostgreSQL to pass its readiness check before it starts the backend.

## Frontend setup

Start the backend and apply its migration as described above. Then configure and run the Next.js app:

```sh
cp frontend/.env.local.example frontend/.env.local
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. The frontend calls the API at `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`). Ensure the root `.env` allows the frontend origin with `CORS_ORIGINS=http://localhost:3000`; if Compose is already running, recreate the backend with `docker compose up -d --force-recreate backend`.

Customers can register from the app. New accounts receive the `CUSTOMER` role. Create an administrator with the backend command below, then sign in through the same login page; role-based navigation sends each user to the appropriate dashboard. Customer pages include service discovery, booking creation, and booking management. Administrator pages include booking totals, service management, and booking status management.

When Compose is running, open a second terminal and apply the database migration:

```sh
docker compose exec backend alembic upgrade head
```

Create the first administrator interactively (the password is not echoed):

```sh
docker compose exec backend python -m app.seed_admin
```

Authentication endpoints are available at `POST /auth/register`, `POST /auth/login`, `POST /auth/token`, and `GET /auth/me`. New registrations always receive the `CUSTOMER` role. JSON clients can use `/auth/login`; Swagger's OAuth2 password flow uses the form-encoded `/auth/token` endpoint with the email in its `username` field. Open `http://localhost:8000/docs` and use **Authorize** to sign in. The signing key and expiry are configured with `JWT_SECRET_KEY` and `ACCESS_TOKEN_EXPIRE_MINUTES`.

Set `CORS_ORIGINS` to a comma-separated list of allowed browser origins, for example `http://localhost:3000,https://booking.example.com`. It defaults to empty, so cross-origin browser access is disabled until configured. Each request is logged with its method, path, status, and duration; query strings and request credentials are not logged. API errors use a JSON object with `detail` and `code`.

Public service browsing is available at `GET /services` and `GET /services/{service_id}`. The list endpoint only returns active services and supports `search`, `min_price`, `max_price`, `sort_by` (`id`, `name`, `price`, `duration_minutes`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`. It returns `{items, total, page, size}`. Public detail requests return `404` for missing or inactive services.

Administrators can manage services with `POST /services`, `PATCH /services/{service_id}`, `PATCH /services/{service_id}/price`, `PATCH /services/{service_id}/availability`, and `DELETE /services/{service_id}`. DELETE soft-deletes a service by setting `is_active=false`. These mutation endpoints require an `ADMIN` bearer token.

Customers can create bookings with `POST /bookings`, list their own bookings with `GET /bookings`, read their own booking with `GET /bookings/{booking_id}`, and cancel eligible bookings with `POST /bookings/{booking_id}/cancel`. Creation requires an active service and a future date/time. Customer lists accept an optional `status`, `sort_by` (`id`, `booking_date`, `start_time`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`, and return the standard paginated response.

Administrators can list and filter all bookings with `GET /admin/bookings`, read a booking with `GET /admin/bookings/{booking_id}`, and change its status with `PATCH /admin/bookings/{booking_id}/status`. Admin listing supports `status`, inclusive `date_from` and `date_to` bounds, `sort_by` (`id`, `booking_date`, `start_time`, `status`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`.

`GET /users` is admin-only and paginated. It supports optional `role` and `search` filters, `sort_by` (`id`, `email`, `full_name`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`; responses never include password hashes.

Bookings start as `PENDING` and follow this state machine: `PENDING` can become `CONFIRMED` or `CANCELLED`; `CONFIRMED` can become `IN_PROGRESS` or `CANCELLED`; `IN_PROGRESS` can become `COMPLETED`; `COMPLETED` and `CANCELLED` are terminal. An invalid status change returns `409 Conflict`. Active bookings (`PENDING`, `CONFIRMED`, or `IN_PROGRESS`) share a capacity limit for each exact service/date/start-time slot. `MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT` sets that limit and defaults to `3`. `CANCELLATION_MIN_HOURS_BEFORE_START` defaults to `2`; customer cancellation is allowed only when the booking starts strictly more than that many hours away. Both settings are passed to the backend by Docker Compose and can be overridden in `.env`.

Run the backend tests locally with:

```sh
python3 -m pip install -r backend/requirements-dev.txt
PYTHONPATH=backend python3 -m pytest backend/tests --cov=app --cov-report=term-missing
```

Export the OpenAPI schema from the repository root with:

```sh
python3 backend/scripts/export_openapi.py
```

The script writes the schema to `docs/openapi.json`. It reads `JWT_SECRET_KEY` from the existing `.env` file.

The backend reads `DATABASE_URL` from its environment. Set the same local database credentials in `DATABASE_URL` and the `POSTGRES_*` variables when you change the defaults.

Stop the services with `docker compose down`. Add `-v` only when you want to delete the local PostgreSQL data.
