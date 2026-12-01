# Entity relationship diagram

The schema stores users, services, and bookings. Each booking belongs to one user and one service.

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : places
    SERVICES ||--o{ BOOKINGS : includes

    USERS {
        int id PK
        string email UK
        string full_name
        string hashed_password
        user_role role
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    SERVICES {
        int id PK
        string name
        string description "nullable"
        decimal price "10,2 and non-negative"
        int duration_minutes
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    BOOKINGS {
        int id PK
        int user_id FK "indexed"
        int service_id FK "indexed"
        date booking_date "indexed"
        time start_time
        booking_status status "indexed"
        string notes "nullable"
        datetime created_at
        datetime updated_at
    }
```

`user_role` has `CUSTOMER` and `ADMIN` values. `booking_status` has `PENDING`, `CONFIRMED`, `IN_PROGRESS`, `COMPLETED`, and `CANCELLED` values. The `services.price` column has a database check constraint that rejects negative values.
