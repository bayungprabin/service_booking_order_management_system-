# Service booking and order management system

## Backend setup

Copy `.env.example` to `.env`, then start PostgreSQL and the API:

```sh
cp .env.example .env
openssl rand -hex 32
# Set SECRET_KEY in .env to the generated value.
docker compose up --build
```

The API listens at `http://localhost:8000`. Check `http://localhost:8000/health` for its health response. Health checks run `SELECT 1` against PostgreSQL. Compose waits for PostgreSQL to pass its readiness check, then the backend applies Alembic migrations before starting Gunicorn.

## Frontend setup

Start the backend and apply its migration as described above. Then configure and run the Next.js app:

```sh
cp frontend/.env.local.example frontend/.env.local
# Set NEXT_PUBLIC_API_URL=http://localhost:8000 in frontend/.env.local.
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. The frontend reads its API origin from `NEXT_PUBLIC_API_URL`. Ensure the root `.env` allows the frontend origin with `CORS_ORIGINS=http://localhost:3000`. If Compose is already running, recreate the backend with `docker compose up -d --force-recreate backend`.

Customers can register from the app. New accounts receive the `CUSTOMER` role. Set `DEMO_ADMIN_PASSWORD` and `DEMO_CUSTOMER_PASSWORD` in the root `.env`, then seed demo accounts and sample services:

```sh
docker compose exec backend python -m app.seed_demo
```

The seed command is safe to rerun. It creates a demo administrator, a demo customer, and three sample services. Existing demo accounts keep their current passwords. Sign in through the app to use role-based navigation. Customer pages include service discovery, booking creation, and booking management. Administrator pages include booking totals, service management, and booking status management.

Authentication endpoints include `POST /auth/register`, `POST /auth/login`, `POST /auth/token`, `POST /auth/refresh`, `POST /auth/logout`, and `GET /auth/me`. New registrations receive the `CUSTOMER` role. JSON clients use `/auth/login`. Swagger's OAuth2 password flow uses the form-encoded `/auth/token` endpoint with the email in its `username` field.

Login returns a short-lived access JWT in JSON. It sets an opaque refresh token in an HttpOnly cookie scoped to `/auth`. `POST /auth/refresh` rotates the cookie and returns a new access JWT. `POST /auth/logout` revokes the token family and clears the cookie. Browser clients must send credentials and add their exact origin to `CORS_ORIGINS`. Development cookies use `SameSite=Lax`. Production cookies use `SameSite=None; Secure`.

Open `http://localhost:8000/docs` and use **Authorize** to sign in. `SECRET_KEY` and `ACCESS_TOKEN_EXPIRE_MINUTES` configure access-token signing and expiry. `REFRESH_TOKEN_EXPIRE_DAYS` sets the refresh-token lifetime and defaults to `30`.

Set `CORS_ORIGINS` to a comma-separated list of allowed browser origins, for example `http://localhost:3000,https://booking.example.com`. An empty value disables cross-origin browser access. Each request is logged with its method, path, status, and duration; query strings and request credentials are not logged. API errors use a JSON object with `detail` and `code`.

Public service browsing is available at `GET /services` and `GET /services/{service_id}`. The list endpoint only returns active services and supports `search`, `min_price`, `max_price`, `sort_by` (`id`, `name`, `price`, `duration_minutes`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`. It returns `{items, total, page, size}`. Public detail requests return `404` for missing or inactive services.

Administrators can manage services with `POST /services`, `PATCH /services/{service_id}`, `PATCH /services/{service_id}/price`, `PATCH /services/{service_id}/availability`, and `DELETE /services/{service_id}`. DELETE soft-deletes a service by setting `is_active=false`. These mutation endpoints require an `ADMIN` bearer token.

Customers can create bookings with `POST /bookings`, list their own bookings with `GET /bookings`, read their own booking with `GET /bookings/{booking_id}`, and cancel eligible bookings with `POST /bookings/{booking_id}/cancel`. Creation requires an active service and a future date/time. Customer lists accept an optional `status`, `sort_by` (`id`, `booking_date`, `start_time`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`, and return the standard paginated response.

Administrators can list and filter all bookings with `GET /admin/bookings`, read a booking with `GET /admin/bookings/{booking_id}`, and change its status with `PATCH /admin/bookings/{booking_id}/status`. Admin listing supports `status`, inclusive `date_from` and `date_to` bounds, `sort_by` (`id`, `booking_date`, `start_time`, `status`, or `created_at`), `sort_order` (`asc` or `desc`), `page`, and `size`.

Live booking updates use `/ws/admin/bookings` for administrators and `/ws/customer/bookings` for customers. Customers receive updates only for their own bookings; both pages refetch their REST list after an event. The in-process WebSocket manager requires one worker and one backend instance. Docker Compose and Render set `WEB_CONCURRENCY=1`; multiple workers or instances require shared publish and subscribe messaging.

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

The script writes the schema to `docs/openapi.json`. It loads the backend settings from the current environment, including values from the root `.env` file.

The backend accepts Render's `postgres://` and `postgresql://` URLs and uses the installed psycopg 3 driver. It preserves URL query options such as `sslmode=require`.

Stop the services with `docker compose down`. Add `-v` only when you want to delete the local PostgreSQL data.

## Live demo

- Frontend: `https://service-booking-order-management-sy.vercel.app`
- Backend: `https://service-booking-order-management-system.onrender.com`
- Swagger: `https://service-booking-order-management-system.onrender.com/docs`
- Demo administrator: `bayungprabin@gmail.com` / `test@123456789`
- Demo customer: `bayungprabin+1@gmail.com` / `test123456789`

See [docs/DEPLOYMENT.md](./docs/DEPLOYMENT.md) for deployment steps and environment variables.
