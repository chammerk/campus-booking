
# High-Level Design

## Distributed System Architecture

```mermaid
flowchart TD
    Client[Client / Swagger UI]

    subgraph Docker Network
        Nginx[Nginx Load Balancer]
        B1[FastAPI Backend 1]
        B2[FastAPI Backend 2]
        DB[(PostgreSQL 16)]
        Redis[(Redis 7 Cache)]
        Volume[(Persistent Data Volume)]
        Secret[(Shared JWT Secret Volume)]
        Init[Bootstrap Service]

        Nginx --> B1
        Nginx --> B2
        B1 --> DB
        B2 --> DB
        B1 --> Redis
        B2 --> Redis
        DB --- Volume
        Init --> DB
        Init --> Secret
        Secret --- B1
        Secret --- B2
    end

    Client --> Nginx
```

## Component Responsibilities

| Component | Responsibility |
|---|---|
| Client | Sends REST API requests |
| Nginx | Load balancing and backend failover |
| Backend 1 | Business logic and API processing |
| Backend 2 | Replicated application instance |
| PostgreSQL | Persistent storage and transactions |
| Redis | Shared building information cache |
| Bootstrap | Migrations, seed data and JWT initialization |
| Docker volumes | Persistent data and shared secret storage |

## Communication

The client communicates with Nginx using HTTP.
Nginx distributes requests between two FastAPI
backend instances.

Both backend instances access the same PostgreSQL
database and Redis cache.

The application instances are stateless.
Authentication tokens use a shared signing secret.

## Fault Tolerance

If one backend becomes unavailable, Nginx routes
requests to the remaining backend.

If Redis becomes unavailable, the application
retrieves building information from PostgreSQL.
