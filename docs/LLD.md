
# Low-Level Design

## Booking Creation Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant N as Nginx
    participant A as FastAPI Backend
    participant D as PostgreSQL

    U->>N: POST /bookings + JWT + Idempotency-Key
    N->>A: Forward request
    A->>A: Validate JWT and input
    A->>D: Check user and role
    A->>D: Claim idempotency key

    alt Existing key and matching request
        D-->>A: Stored response
        A-->>N: 201 Original response
        N-->>U: 201 Created
    else Existing key and different request
        A-->>N: 409 Conflict
        N-->>U: 409 Conflict
    else New request
        A->>D: SELECT room FOR UPDATE
        A->>D: Check overlapping bookings

        alt Room already booked
            A->>D: Rollback transaction
            A-->>N: 409 Conflict
            N-->>U: 409 Conflict
        else Room available
            A->>D: Insert booking
            A->>D: Insert audit log
            A->>D: Store idempotency response
            A->>D: COMMIT
            A-->>N: 201 Created
            N-->>U: Booking details
        end
    end
```

## Application Modules

| Module | Responsibility |
|---|---|
| main.py | Application entry point and authentication endpoints |
| database.py | Database engine and sessions |
| models.py | SQLAlchemy database models |
| schemas.py | Request validation and response schemas |
| auth.py | Authentication and access control |
| security.py | Password hashing and JWT management |
| rooms.py | Room and building management |
| bookings.py | Reservation business logic |
| idempotency.py | Reusable idempotency operations |
| cache.py | Redis caching and database fallback support |
| seed.py | Initial database data |
| bootstrap.py | Automatic system initialization |

## Concurrency Control

Room-level locking is implemented using
SELECT FOR UPDATE.

Under PostgreSQL Read Committed isolation,
competing booking transactions are serialized
for the same room.

The second transaction checks availability
after the first transaction finishes.

## Transaction Atomicity

The booking record, audit record, and stored
idempotency response are committed together.

If the transaction fails, its uncommitted
changes are rolled back.
