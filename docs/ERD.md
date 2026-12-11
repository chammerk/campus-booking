
# Entity-Relationship Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    BUILDINGS ||--o{ ROOMS : contains
    USERS ||--o{ BOOKINGS : creates
    ROOMS ||--o{ BOOKINGS : receives
    USERS ||--o{ IDEMPOTENCY_KEYS : owns
    USERS ||--o{ AUDIT_LOGS : generates

    ROLES {
        int id PK
        string name UK
    }

    USERS {
        int id PK
        string full_name
        string email UK
        string password_hash
        int role_id FK
        datetime created_at
    }

    BUILDINGS {
        int id PK
        string name UK
        string address
    }

    ROOMS {
        int id PK
        int building_id FK
        string room_number
        int capacity
        boolean is_active
    }

    BOOKINGS {
        int id PK
        int user_id FK
        int room_id FK
        datetime start_time
        datetime end_time
        string status
        datetime created_at
    }

    IDEMPOTENCY_KEYS {
        int id PK
        int user_id FK
        string key
        string request_hash
        json response
        int status_code
        datetime created_at
    }

    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        text details
        datetime created_at
    }
```

## Database Normalization

The relational schema is designed according
to Third Normal Form principles.

- First Normal Form: core relational attributes
  contain atomic values.
- Second Normal Form: non-key attributes depend
  on their table's primary key.
- Third Normal Form: roles, users, buildings,
  rooms and bookings are separated to reduce
  transitive dependencies and data duplication.

The JSON response in the idempotency table is
an intentional stored API response snapshot.

## Integrity Constraints

- Unique user email.
- Unique role name.
- Unique building name.
- Unique room number within a building.
- Positive room capacity.
- Booking end time must be after start time.
- Booking status must be confirmed or cancelled.
- Unique idempotency key per user.

## Relationships

The database uses primary and foreign keys
to maintain referential integrity.

Indexes on frequently queried foreign keys
support efficient room and booking searches.
