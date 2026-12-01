# Service booking and order management system

## Backend setup

Copy `.env.example` to `.env`, then start PostgreSQL and the API:

```sh
cp .env.example .env
docker compose up --build
```

The API listens at `http://localhost:8000`. Check `http://localhost:8000/health` for its health response. Compose waits for PostgreSQL to pass its readiness check before it starts the backend.

Stop the services with `docker compose down`. Add `-v` only when you want to delete the local PostgreSQL data.
