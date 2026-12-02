# Deploy to Vercel and Render

Deploy the Next.js frontend to Vercel and the FastAPI backend to Render. The backend image runs Alembic migrations before Gunicorn starts. Render runs the demo seed command once after the first successful deployment.

## Environment variables

Set the following variables in the Render service.

| Variable | Description |
| --- | --- |
| `APP_NAME` | API title shown in Swagger. |
| `ENVIRONMENT` | Runtime environment. Use `production` on Render. |
| `LOG_LEVEL` | Backend log level. Use `INFO` in production. |
| `DATABASE_URL` | Render Postgres internal connection URL. |
| `CORS_ORIGINS` | Comma-separated browser origins allowed to call the API. It can be empty until Vercel is deployed. |
| `SECRET_KEY` | At least 32 characters used to sign access tokens. Render generates this value in `render.yaml`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime in minutes. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token lifetime in days. Defaults to `30`. |
| `MAX_BOOKINGS_PER_SERVICE_PER_TIME_SLOT` | Maximum active bookings for a service and time slot. |
| `CANCELLATION_MIN_HOURS_BEFORE_START` | Minimum hours before a booking when a customer can cancel. |
| `WEB_CONCURRENCY` | Gunicorn worker count. The Blueprint sets this to one. |

Render supplies `PORT` to the container. Do not set it in the dashboard.

Set these additional variables for the demo seed command.

| Variable | Description |
| --- | --- |
| `DEMO_ADMIN_EMAIL` | Email address for the demo administrator. |
| `DEMO_ADMIN_PASSWORD` | Password for the demo administrator. |
| `DEMO_CUSTOMER_EMAIL` | Email address for the demo customer. |
| `DEMO_CUSTOMER_PASSWORD` | Password for the demo customer. |

Use distinct demo emails and passwords. Passwords must contain at least eight characters and no more than 72 UTF-8 bytes. The seed command does not print passwords or reset passwords for existing accounts.

Set this variable in the Vercel project.

| Variable | Description |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Public base URL of the Render API. Next.js embeds this value during the Vercel build. |

## Deployment order

Follow these steps in order.

1. **Create the Render Postgres database.** In the Render Dashboard, create a Postgres database. Choose a region that matches the backend service. Wait until the database is available, then copy its internal connection URL.
2. **Create the Render backend.** In the Render Dashboard, create a Blueprint from this repository and use [render.yaml](../render.yaml). Set `DATABASE_URL` to the database's internal connection URL. Keep `CORS_ORIGINS` empty for now. Enter the demo email addresses and passwords when Render prompts for the `sync: false` values. Render generates `SECRET_KEY`. Deploy the service and wait for `/health` to pass. The container applies `alembic upgrade head` before it starts Gunicorn.
3. **Seed demo data.** The Blueprint's `initialDeployHook` runs `python -m app.seed_demo` after the backend's first successful deployment. Confirm that the deploy output reports the number of created users and services. The hook runs only once. To run the command again, use the Shell page for a paid Render web service. Free Render web services do not provide dashboard Shell access.
4. **Create the Vercel frontend.** In the Vercel Dashboard, import the repository and set the project root directory to `frontend`. Add `NEXT_PUBLIC_API_URL` with the Render backend's public base URL, without a trailing slash. Add it to the Production environment before the first build, then deploy. Vercel uses Next.js routing for nested pages such as `/admin/bookings`; no SPA rewrite file is needed.
5. **Allow the deployed frontend in CORS.** In the Render Dashboard, open the backend's environment variables. Set `CORS_ORIGINS` to the exact Vercel origin, including `https://` and excluding any path or trailing slash. Refresh and logout requests also validate this origin because they use the HttpOnly refresh cookie. Save the change and wait for Render to redeploy.

The backend accepts `postgres://` and `postgresql://` URLs and selects psycopg 3. It preserves query parameters such as `sslmode=require`. Use the connection URL supplied by Render. If your database provider requires SSL, include its required SSL query parameter.

## Post-deploy smoke tests

- Open the backend `/health` URL. Confirm that it returns HTTP 200 and `{"status":"ok"}`.
- Open the backend `/docs` URL. Confirm that Swagger loads and the API schema is available.
- Review the Render deploy output. Confirm that Alembic reaches the current revision and the initial seed hook completes.
- Sign in with each demo account. Confirm that the administrator and customer receive their expected roles.
- Open the Vercel frontend and sign in as the demo administrator.
- Refresh `/admin/bookings` directly. Confirm that the page loads instead of returning a 404.
- Browse the seeded services, create a customer booking, and confirm that the administrator can see it.
- Open the browser developer console. Confirm that API requests succeed without CORS errors.

## Troubleshooting

### CORS errors

Set `CORS_ORIGINS` to the exact origin shown in the browser address bar. Include the scheme and hostname. Do not include a path or trailing slash. Separate multiple origins with commas. Save the Render environment change and wait for a new deploy.

### Database connection errors

Use the Render Postgres internal connection URL and place the database and backend in the same region. Check the Render database status and the backend's `DATABASE_URL` value. The backend normalizes `postgres://` and `postgresql://` schemes. If the provider requires TLS, add its required `sslmode` query value and URL-encode special characters in the connection string.

If startup fails during `alembic upgrade head`, check the database URL, credentials, network access, and migration output in the Render logs. The backend does not start when a migration fails.

### Cold starts

Render's free web service can sleep while idle. The first request after an idle period can take longer while the service starts. Wait for the instance to wake, then retry `/health`. Choose an always-on paid plan if the application needs predictable response times.
