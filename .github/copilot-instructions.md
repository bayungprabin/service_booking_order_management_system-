# Project instructions

Build the service booking and order management system using the stack and rules below. Follow existing code and configuration when they already establish a pattern.

## Stack and structure

- Use Python 3.11, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, and PostgreSQL for the backend.
- Use JWT access tokens with expiry, bcrypt or passlib password hashing, and RBAC roles `CUSTOMER` and `ADMIN`.
- Use `pydantic-settings` for environment-based configuration. Keep secrets out of source code.
- Use Docker and Docker Compose for infrastructure.
- Use TypeScript and Tailwind CSS with the frontend framework already configured in the repository: Next.js App Router or React with Vite. Do not combine them or introduce the second option.
- Keep backend code under `backend/app/`. Put versioned routes in `api/v1/routes`, configuration, security, logging, and exceptions in `core`, session and base setup in `db`, ORM models in `models`, Pydantic types in `schemas`, business logic in `services`, dependencies in `deps.py`, and app startup in `main.py`.
- Keep routes thin. Put business logic in `services/`. Add a `repositories/` layer only when the existing code or requested change calls for it.
- Put backend tests in `backend/tests` and migrations in `backend/alembic`.

## Backend rules

- Define Pydantic schemas for every request and response. Never return password hashes.
- Inject the database session and current user. Use a reusable `require_role(...)` dependency for role checks.
- Use centralized exception handlers that return `{"detail": ..., "code": ...}`.
- Use the appropriate HTTP status code, including 201 for creation, 204 for deletion, 401 for unauthenticated requests, 403 for forbidden requests, 404 for missing resources, 409 for conflicts, and 422 for invalid input.
- Support pagination, filtering, and sorting on list endpoints. Return `{"items": ..., "total": ..., "page": ..., "size": ...}`.
- Avoid N+1 queries. Use SQLAlchemy loading options such as `selectinload` or `joinedload` when needed.
- Wrap multi-step writes in a transaction.
- Enforce booking status changes in one transition map: `PENDING` can move to `CONFIRMED` or `CANCELLED`; `CONFIRMED` can move to `IN_PROGRESS` or `CANCELLED`; `IN_PROGRESS` can move to `COMPLETED`; `COMPLETED` and `CANCELLED` are terminal.
- Add type hints and meaningful logs.

## Frontend rules

- Build reusable components and provide loading, error, and empty states.
- Validate forms with `react-hook-form` and `zod`.
- Use a typed API client and protect routes by user role.

## Changes and checks

- Follow the repository's existing patterns and commands. Add or update focused tests for behavior changes, then run the relevant checks.
- Update the README when a change affects setup or documented workflows.
