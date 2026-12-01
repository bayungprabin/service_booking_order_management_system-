# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js App Router with TypeScript and Tailwind CSS, as selected by the user. Backend: FastAPI and PostgreSQL.

## Users

- Customers browse services, schedule bookings, and manage their bookings.
- Administrators manage services and bookings.

## Product Purpose

Enable customers to book services online and give administrators a place to manage services and booking operations.

## Positioning

No differentiated market position has been established.

## Capabilities and Constraints

- Customers can register, sign in, browse and search active services, view service details, create bookings, view their bookings, and cancel eligible bookings.
- Administrators can view booking status counts, create, edit, and deactivate services, filter bookings by status and date, and change booking status through valid transitions.
- Booking transitions are constrained by the backend state machine. Booking cancellation and capacity rules are enforced by the API.
- The existing backend is FastAPI. Its documented API is at `/docs`; browser requests require an allowed origin in `CORS_ORIGINS`.

## Evidence on Hand

- The FastAPI backend and its OpenAPI schema are in this repository.
- No product logo, brand guide, testimonials, or customer evidence is present.

## Product Principles

- Help customers reach service details and booking with minimal friction.
- Make booking status and available actions clear.
- Keep customer and administrator workflows distinct and protect them by role.
- Reflect backend validation and state transitions instead of implying unsupported actions.
